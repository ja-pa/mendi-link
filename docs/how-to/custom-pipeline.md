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
    STREAM["Mendi.frames()"] --> VALID{"ir > amb &<br/>red > amb?"}
    VALID -- "No" --> SKIP["Skip idle frame"]
    VALID -- "Yes" --> BASE{"Baseline<br/>ready?"}
    BASE -- "Collecting N" --> ACCUM["Average N resting<br/>frames → Baseline"]
    BASE -- "Locked" --> IMU{"IMU delta<br/>< threshold?"}
    IMU -- "Motion spike" --> FLAG["Flag / hold artifact"]
    IMU -- "Steady" --> EST["calibration.estimate()<br/>ΔHbO, ΔHbR (µM)"]
```

---

## 1. Average multiple frames for a stable baseline

A noisy single-frame baseline introduces a constant offset into every subsequent $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ sample in the session. Averaging the ambient-corrected counts over 5–15 resting frames produces a much cleaner reference `Frame`:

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

This self-contained script collects a 5-frame resting baseline, monitors battery level before starting, flags motion spikes, and prints clean estimates:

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

        async with headband.frames(request_optical=True, request_pause=1.0) as stream:
            # Phase 1: Collect 5 usable baseline frames
            resting: list[Frame] = []
            print("Collecting 5 resting baseline frames—keep still...")
            async with asyncio.timeout(40):
                async for frame in stream:
                    if is_usable(frame):
                        resting.append(frame)
                        if len(resting) == 5:
                            break

            baseline = Frame(
                ir_left=round(sum(f.ir_left - f.ambient_left for f in resting) / len(resting)),
                red_left=round(sum(f.red_left - f.ambient_left for f in resting) / len(resting)),
                ambient_left=0,
            )
            prev_frame = resting[-1]

            # Phase 2: Stream 10 post-baseline estimates with motion gating
            print("step,delta_hbo_um,delta_hbr_um,temp_c,motion_ok")
            emitted = 0
            async for frame in stream:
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

Always archive raw `Frame` messages during experiments so you can re-analyze sessions with updated calibrations, alternate channels (`left` vs. `right`), or bandpass filters. Each `Frame` supports both compact binary wire serialization (`SerializeToString()` / `Frame.FromString()`) and Python `pickle`:

```python
import json
import time
from base64 import b64decode, b64encode
from pathlib import Path
from mendi_link import Frame


def save_frame_jsonl(path: Path, frame: Frame, timestamp_s: float | None = None) -> None:
    """Append a timestamped binary-accurate Frame payload to a JSON Lines file."""
    record = {
        "ts": time.monotonic() if timestamp_s is None else timestamp_s,
        "pb_b64": b64encode(frame.SerializeToString()).decode("ascii"),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def load_frames_jsonl(path: Path) -> list[tuple[float, Frame]]:
    """Replay recorded (timestamp, Frame) pairs from disk."""
    replayed: list[tuple[float, Frame]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            frame = Frame.FromString(b64decode(record["pb_b64"]))
            replayed.append((float(record["ts"]), frame))
    return replayed
```
