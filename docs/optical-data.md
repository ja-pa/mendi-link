---
title: Capture optical samples
description: Stream passive or actively requested optical frames, validate ambient subtraction, and tune buffer capacity.
sidebar_position: 5
---

# Capture optical samples

Once you have [verified your BLE connection](quickstart.md), use [`headband.frames()`](api.md#mendi_link.client.Mendi.frames) to receive live [`Frame`](api.md#frame-protobuf-message) notifications from GATT characteristic `ABB1`.

---

## Choose a stream

| Goal | Call | Behavior |
| --- | --- | --- |
| Read live optical counts | `headband.frames(request_optical=True)` | Start continuous sampling on entry and request stop on exit. |
| Record a session | `headband.timed_frames(request_optical=True)` | Same stream with host timing, sequence numbers and queue loss counts. |
| Observe an existing stream | `headband.frames()` or `headband.timed_frames()` | Subscribe to `ABB1` only. An idle device may stay silent or send motion without optical counts. |

Use one subscription per connection. If a recorder and chart both need data, feed both from the same loop. A one-shot `await headband.frame()` reads a snapshot without starting sampling.

!!! tip "Migrating from 0.1.5"
    Remove `request_pause` from active capture calls. It still has to be positive and finite when supplied, but no longer controls sampling. To show one update per second, keep draining the stream and update the display once per second using elapsed time.

## Collect a bounded batch of usable optical readings

Save the script below as `capture.py` and run `python capture.py` while wearing the headband comfortably against your forehead (clear any hair from beneath the optical windows).

```python
import asyncio
from mendi_link import Frame, connect


def is_usable_left(frame: Frame) -> bool:
    """Require strictly positive IR and Red counts after dark ambient subtraction."""
    return min(frame.ir_left, frame.red_left) > frame.ambient_left


async def main() -> None:
    target_samples = 5
    async with asyncio.timeout(60):
        async with connect() as headband:
            async with headband.frames(request_optical=True) as frames:
                collected = 0
                print("ir_left,red_left,ambient_left,temperature_c")
                async for frame in frames:
                    if not is_usable_left(frame):
                        continue
                    print(
                        f"{frame.ir_left},{frame.red_left},"
                        f"{frame.ambient_left},{frame.temperature_c:.2f}"
                    )
                    collected += 1
                    if collected == target_samples:
                        return
                raise RuntimeError(f"Disconnected early after {collected}/{target_samples} samples")


asyncio.run(main())
```

### Why filter with `min(ir, red) > ambient`?

Each optical channel reports three raw integers:

- `ir_<channel>` — Photodiode count during infrared LED illumination (signal + ambient background).
- `red_<channel>` — Photodiode count during red LED illumination (signal + ambient background).
- `ambient_<channel>` — Photodiode count with both LEDs off (ambient background only).

Subtracting `ambient_<channel>` isolates the light returned through tissue. Idle frames (`0, 0, 0`) or frames captured while putting on the headband can violate `ir - ambient > 0` or `red - ambient > 0`, which cannot be passed to a logarithm in Beer–Lambert calculations.

---

## Read all three optical channels and motion together

Every `Frame` carries three optical channels (`left`, `right`, `pulse`), 6-axis motion (`acc_x/y/z`, `ang_x/y/z`), and `temperature_c`:

```python
from mendi_link import Frame


def summarize_frame(frame: Frame) -> dict[str, tuple[int, int] | float]:
    """Return ambient-corrected (IR, Red) pairs for all 3 channels plus temperature."""
    return {
        "left_corrected": (frame.ir_left - frame.ambient_left, frame.red_left - frame.ambient_left),
        "right_corrected": (frame.ir_right - frame.ambient_right, frame.red_right - frame.ambient_right),
        "pulse_corrected": (frame.ir_pulse - frame.ambient_pulse, frame.red_pulse - frame.ambient_pulse),
        "accel_l1": abs(frame.acc_x) + abs(frame.acc_y) + abs(frame.acc_z),
        "temperature_c": frame.temperature_c,
    }
```

---

## Measure delivery and queue losses

Each [`TimedFrame`](api.md#mendi_link.client.TimedFrame) keeps the decoded `frame` and three values that apply to this subscription.

| Field | How to interpret it |
| --- | --- |
| `received_ns` | Host `time.perf_counter_ns()` at the BLE callback, before queuing. Subtract the first timestamp for elapsed nanoseconds. This clock has no UTC origin. |
| `sequence_number` | Starts at 1 and advances for each accepted callback. A jump between consecutive unfiltered results means the consumer missed queued frames. |
| `queue_dropped_total` | Cumulative oldest-frame evictions when the consumer retrieves this frame. Resets on each subscription. Frames lost before the callback are invisible to this counter. |

For a batch of `n` delivered frames, divide `n - 1` by elapsed seconds from first to last receipt. Skip zero-duration windows. Equal timestamps and uneven intervals are possible. Count usable, changed optical samples separately if that is the quantity your experiment needs.

One 60-second Mendi V4 run on Windows with the throughput preference enabled yielded **31.19 changed bilateral optical samples/s**, with a maximum gap of **117 ms**. This observation depends on the device, adapter and host. Measure each recording before assuming a fixed rate.

### Handling slow consumers (`capacity`)

Both streams buffer 128 pending notifications by default. When full, the queue discards the oldest pending item. Increase `capacity` to absorb short stalls. For sustained losses, move blocking writes or expensive plotting out of the capture loop. Preserve receipt times across gaps and record any additional drops in downstream queues separately.

## Experimental heart rate

Use the existing optical stream. Keep a rolling buffer for each subscription
and compute pulse rate off the BLE event loop. You can also pass the same
60-second buffer used for breathing to both functions.

```python
import asyncio
from collections import deque

from mendi_link import estimate_heart_rate


async def monitor_pulse(headband):
    window = deque()
    next_update = None
    async with headband.timed_frames(request_optical=True) as stream:
        async for sample in stream:
            now = sample.received_ns
            window.append(sample)
            while window[0].received_ns < now - 16_000_000_000:
                window.popleft()
            if next_update is None:
                next_update = now + 16_000_000_000
            if now >= next_update:
                next_update = now + 2_000_000_000
                result = await asyncio.to_thread(estimate_heart_rate, list(window))
                if result is None:
                    print("Pulse estimate unavailable")
                else:
                    print(f"{result.bpm:.1f} BPM ({result.agreeing_channels} channels)")
```

The estimator uses the last 16 seconds and requires at least 15 seconds at
10 frames/s or more, consecutive sequence numbers, a stable queue loss count
and no receipt gap over 400 ms. It subtracts ambient counts and searches for
a concentrated spectral peak in each detrended, Hann-windowed signal.
Both pulse wavelengths must agree within 3 BPM. At least one forehead IR
peak must be within 3 BPM of their mean. The result reports that mean in
the range 43–165 BPM, the number of agreeing channels (3 or 4) and the
actual window duration in seconds.

Treat `None` as unavailable. Shared motion, harmonics or poor sensor contact
can still produce a misleading estimate. This experimental optical estimate
has no independent clinical validation. Do not use it for medical monitoring
or to derive individual beat intervals.

## Experimental breathing rate

Call this helper every few seconds with consecutive samples from one subscription.
A new subscription needs a fresh buffer. No additional dependencies are required.

```python
import asyncio
from collections import deque

from mendi_link import estimate_breathing_rate


async def monitor_breathing(headband):
    window = deque()
    next_update = None
    async with headband.timed_frames(request_optical=True) as stream:
        async for sample in stream:
            now = sample.received_ns
            window.append(sample)
            while window[0].received_ns < now - 60_000_000_000:
                window.popleft()
            if next_update is None:
                next_update = now + 60_000_000_000
            if now >= next_update:
                next_update = now + 5_000_000_000
                result = await asyncio.to_thread(estimate_breathing_rate, list(window))
                if result is None:
                    print("Breathing estimate unavailable")
                else:
                    print(result.breaths_per_minute, "breaths/min (experimental)",
                          result.agreeing_axes, "axes agree")
```

The function examines the last 60 seconds and requires at least 59 seconds
of coverage at 10 frames/s or more. Gaps over 400 ms, sequence breaks,
queue losses, large excursions or ambiguous spectra return `None`.
A missing estimate says nothing about whether the wearer is breathing.

After linear detrending and Hann windowing, the estimator searches for a
shared accelerometer rhythm from 6 to 28 cycles/min. It uses uniform spacing
over the measured span to tolerate bursty BLE delivery. At least two axes
must show a concentrated peak within 1.2 cycles/min of the combined peak.
The 0.1/min search grid describes numerical spacing, not accuracy.
`BreathingEstimate.window_seconds` reports the analyzed span.
`agreeing_axes` counts axes, not independent sensors.

Use only for exploratory recordings at rest. Regular movements, posture
changes and harmonics can produce false estimates. Thresholds are heuristic.
Paced cues do not establish actual respiratory rate. Never use this output
for clinical decisions, alarms or apnea detection.

## Next steps

- Convert streamed counts into $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ CSV files in [Record changes as CSV](how-to/hemoglobin-cli.md).
- Add multi-frame baseline averaging and motion rejection in [Build a real-time pipeline](how-to/custom-pipeline.md).
