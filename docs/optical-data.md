---
title: Capture optical samples
description: Stream passive or actively requested optical frames, validate ambient subtraction, and tune buffer capacity.
sidebar_position: 5
---

# Capture optical samples

Once you have [verified your BLE connection](quickstart.md), use [`headband.frames()`](api.md#mendi_link.client.Mendi.frames) to receive live [`Frame`](api.md#frame-protobuf-message) notifications from GATT characteristic `ABB1`.

---

## Choose passive vs. requested optical capture

Depending on firmware state and host OS, a Mendi V4 headband either streams optical frames autonomously on `ABB1` or waits for a diagnostics subscription trigger on `ABB5`:

| Mode | Call | How it works | When to use |
| --- | --- | --- | --- |
| **Requested** *(recommended default for V4 on Windows)* | `headband.frames(request_optical=True, request_pause=2.0)` | Subscribes to `ABB1` + `ABB4`, then repeatedly enables `ABB5` notifications, waits up to `3 s` for an `ABB1` frame, unsubscribes `ABB5`, and pauses `request_pause` seconds. | Devices where passive `ABB1` subscriptions stay silent or omit optical counts. |
| **Passive** | `headband.frames()` | Subscribes only to `ABB1` notifications and yields every frame pushed by the headband. | Firmware or test harnesses that already stream `ABB1` frames continuously. |

```mermaid
sequenceDiagram
    participant App as Python App
    participant Mendi as Mendi.frames(request_optical=True)
    participant HW as Mendi V4 (BLE GATT)

    App->>Mendi: async with headband.frames(request_optical=True)
    Mendi->>HW: start_notify(ABB1) + start_notify(ABB4)
    loop Until context exit or disconnect
        Mendi->>HW: start_notify(ABB5)
        HW-->>Mendi: ABB1 notification (Frame bytes, wait <= 3 s)
        Mendi->>HW: stop_notify(ABB5)
        Mendi-->>App: yield Frame
        Note over Mendi: Pause request_pause seconds (default 2.0 s)
    end
    App->>Mendi: exit async with
    Mendi->>HW: stop_notify(ABB4) + stop_notify(ABB1)
```

---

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
            async with headband.frames(request_optical=True, request_pause=1.0) as frames:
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

## Tune polling rate and queue capacity

### Adjusting `request_pause`

In requested mode (`request_optical=True`), total time between frames equals:

$$\Delta t_{\text{frame}} \approx t_{\text{ABB5 subscribe}} + t_{\text{device response}} + t_{\text{ABB5 unsubscribe}} + \texttt{request\_pause}$$

Lower `request_pause` (for example `request_pause=0.5`) to poll faster, or raise it (for example `request_pause=5.0`) for low-duty-cycle monitoring. `request_pause` must always be finite and strictly positive (`> 0`).

### Handling slow consumers (`capacity`)

`headband.frames(capacity=128)` buffers raw notification bytes in a bounded `asyncio.Queue`. If your loop performs heavy plotting or synchronous I/O and lets the queue fill up:

- The **oldest** pending frame in the queue is discarded (`queue.get_nowait()`), and the newest frame is appended.
- BLE notification callbacks are never blocked.
- Only **one** `headband.frames(...)` context and one consumer coroutine should be active per `Mendi` connection; opening a second concurrent `frames()` context raises `RuntimeError`.

## Next steps

- Convert streamed counts into $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ CSV files in [Record changes as CSV](how-to/hemoglobin-cli.md).
- Add multi-frame baseline averaging and motion rejection in [Build a real-time pipeline](how-to/custom-pipeline.md).
