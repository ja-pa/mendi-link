---
title: Build a real-time pipeline
description: Combine multi-frame baseline averaging, IMU motion-artifact gating, and binary protobuf recording in Python.
sidebar_position: 7
---

# Build a real-time pipeline

The bundled CLI script uses a single initial frame as its baseline for simplicity. When building a research or biofeedback application, three upgrades dramatically improve signal quality and reproducibility:

1. **Multi-frame baseline averaging** to reduce shot noise in $I_{0,\text{IR}}$ and $I_{0,\text{Red}}$.
2. **Motion-artifact gating** using the onboard 6-axis IMU (`acc_*`, `ang_*`).
3. **Raw binary `Frame` recording & replay** so you can re-run filters or updated calibrations offline without losing raw telemetry.

```mermaid
flowchart LR
    STREAM["Mendi.timed_frames()"] --> VALID{"ir > amb &<br/>red > amb?"}
    VALID -- "No" --> SKIP["Skip idle frame"]
    VALID -- "Yes" --> BASE{"Baseline<br/>ready?"}
    BASE -- "Collecting N" --> ACCUM["Average N resting<br/>frames → Baseline"]
    BASE -- "Locked" --> IMU{"IMU delta<br/>< threshold?"}
    IMU -- "Motion spike" --> FLAG["Flag / hold artifact"]
    IMU -- "Steady" --> EST["calibration.estimate()<br/>ΔHbO, ΔHbR (µM)"]
```

---

## 1. Average multiple frames for a stable baseline

A noisy single-frame baseline introduces a constant offset into every subsequent $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ sample in the session. Average ambient-corrected counts over a resting interval chosen for your experiment. At 30 frames/s, five frames cover only a fraction of a second. Use receipt times to define the interval.

```python
from collections.abc import Iterable
from mendi_link import Frame


def average_left_baseline(frames: Iterable[Frame]) -> Frame:
    """Average ambient-corrected left-channel intensities across resting frames."""
    ir_corrected: list[int] = []
    red_corrected: list[int] = []

    for frame in frames:
        ir = frame.ir_left - frame.ambient_left
        red = frame.red_left - frame.ambient_left
        if ir > 0 and red > 0:
            ir_corrected.append(ir)
            red_corrected.append(red)

    if not ir_corrected:
        raise ValueError("No valid optical frames available to form a baseline")

    mean_ir = round(sum(ir_corrected) / len(ir_corrected))
    mean_red = round(sum(red_corrected) / len(red_corrected))
    # Store already-corrected averages with ambient_left=0
    return Frame(ir_left=mean_ir, red_left=mean_red, ambient_left=0)
```

Because `estimate()` computes `ir_left - ambient_left`, setting `ir_left=mean_ir`, `red_left=mean_red`, and `ambient_left=0` in the synthetic baseline `Frame` feeds the exact mean corrected intensities into $\log_{10}(I_0 / I)$!

---

## 2. Gate head-movement artifacts with the IMU

Forehead optode slip changes optical coupling abruptly and mimics large hemodynamic swings. Because every `Frame` carries simultaneous accelerometer (`acc_x`, `acc_y`, `acc_z`) and angular motion (`ang_x`, `ang_y`, `ang_z`) counts, you can compare consecutive frames to detect sudden movement:

```python
import math
from mendi_link import Frame


def motion_step(current: Frame, previous: Frame) -> tuple[float, float]:
    """Compute Euclidean frame-to-frame step in accelerometer and angular counts."""
    accel_delta = math.sqrt(
        (current.acc_x - previous.acc_x) ** 2
        + (current.acc_y - previous.acc_y) ** 2
        + (current.acc_z - previous.acc_z) ** 2
    )
    ang_delta = math.sqrt(
        (current.ang_x - previous.ang_x) ** 2
        + (current.ang_y - previous.ang_y) ** 2
        + (current.ang_z - previous.ang_z) ** 2
    )
    return accel_delta, ang_delta
```

---

## 3. Complete pipeline: baseline + motion check + live estimation

This self-contained script collects a five-second resting baseline using host receipt times, monitors battery level before starting, flags motion spikes, and prints estimates with motion flags:

```python
import asyncio
import math
from mendi_link import Frame, HemoglobinCalibration, connect


def is_usable(frame: Frame) -> bool:
    return min(frame.ir_left, frame.red_left) > frame.ambient_left


def accel_jump(curr: Frame, prev: Frame) -> float:
    return math.hypot(
        curr.acc_x - prev.acc_x,
        curr.acc_y - prev.acc_y,
        curr.acc_z - prev.acc_z,
    )


async def run_session(calibration: HemoglobinCalibration, accel_limit: float = 1500.0) -> None:
    async with connect(timeout=10.0) as headband:
        battery = await headband.battery()
        if battery.percentage < 10 and not battery.charging:
            print(f"Warning: low headband battery ({battery.voltage_mv} mV)")

        async with headband.timed_frames(request_optical=True) as stream:
            resting: list[Frame] = []
            print("Keep still for five seconds...")
            async with asyncio.timeout(40):
                first_ns = None
                async for item in stream:
                    if item.queue_dropped_total:
                        raise RuntimeError("Host queue overflow during baseline")
                    if not is_usable(item.frame):
                        continue
                    if first_ns is None:
                        first_ns = item.received_ns
                    resting.append(item.frame)
                    if item.received_ns - first_ns >= 5_000_000_000:
                        break
                else:
                    raise RuntimeError("Disconnected during baseline")

            baseline = Frame(
                ir_left=round(sum(f.ir_left - f.ambient_left for f in resting) / len(resting)),
                red_left=round(sum(f.red_left - f.ambient_left for f in resting) / len(resting)),
                ambient_left=0,
            )
            prev_frame = resting[-1]

            # Phase 2: Stream 10 post-baseline estimates with motion gating
            print("step,delta_hbo_um,delta_hbr_um,temp_c,motion_ok")
            emitted = 0
            async for item in stream:
                frame = item.frame
                if not is_usable(frame):
                    continue
                motion_ok = accel_jump(frame, prev_frame) <= accel_limit
                prev_frame = frame
                change = calibration.estimate(frame, baseline=baseline, channel="left")
                emitted += 1
                print(
                    f"{emitted},{change.delta_hbo_um:+.2f},{change.delta_hbr_um:+.2f},"
                    f"{frame.temperature_c:.2f},{motion_ok}"
                )
                if emitted == 10:
                    return
```

---

## 4. Record and replay raw Protobuf frames

Keep the original counts so you can change calibration or channel later. Capture a bounded batch with `timed_frames()` and save it after leaving the stream. This keeps file I/O out of the callback path. For long sessions, send batches to a separate writer and track its backlog.

```python
import asyncio
import json
from base64 import b64decode, b64encode
from pathlib import Path
from mendi_link import Frame, TimedFrame, connect


async def record(path: Path) -> None:
    async with connect() as headband:
        async with asyncio.timeout(30):
            async with headband.timed_frames(request_optical=True) as stream:
                batch = [await anext(stream) for _ in range(100)]

    with path.open("x", encoding="utf-8") as handle:
        for item in batch:
            row = {
                "received_ns": item.received_ns,
                "sequence_number": item.sequence_number,
                "queue_dropped_total": item.queue_dropped_total,
                "pb_b64": b64encode(item.frame.SerializeToString()).decode("ascii"),
            }
            handle.write(json.dumps(row) + "\n")


def replay(path: Path) -> list[TimedFrame]:
    with path.open(encoding="utf-8") as handle:
        return [
            TimedFrame(
                frame=Frame.FromString(b64decode(row["pb_b64"])),
                received_ns=row["received_ns"],
                sequence_number=row["sequence_number"],
                queue_dropped_total=row["queue_dropped_total"],
            )
            for row in map(json.loads, handle)
        ]


if __name__ == "__main__":
    path = Path("session.jsonl")
    asyncio.run(record(path))
    samples = replay(path)
    print(len(samples), samples[-1].queue_dropped_total)
```

Use a fresh filename per subscription. The example creates the file only after all 100 frames arrive and refuses to overwrite an existing session. Subtract the first `received_ns` to reconstruct elapsed time. Store a separate wall-clock reference if you need to align the session with external events.
