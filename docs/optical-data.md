---
title: Capture optical data
description: Receive live ABB1 optical frames and prepare a baseline for HbO and HbR.
sidebar_position: 4
---

# Capture optical data

## Receive live frames

Power on the headband, disconnect USB, and place it on your forehead. Run the following program to request three frames from a headband that responds to the ABB5 subscription sequence. If your firmware already streams ABB1 continuously, omit `request_optical=True`. See [how the BLE subscriptions work](explanation/measurements.md#ble-subscriptions).

```python
import asyncio

from mendi_link import connect


async def main():
    async with connect() as headband:
        async with asyncio.timeout(20):
            async with headband.frames(request_optical=True) as frames:
                for _ in range(3):
                    frame = await anext(frames)
                    print(frame.ir_left, frame.red_left, frame.ambient_left)


asyncio.run(main())
```

Use one consumer per subscription. If the deadline expires or optical fields are missing, follow [the troubleshooting guide](how-to/troubleshoot.md#the-headband-connects-but-no-optical-frames-arrive).

## Estimate HbO and HbR changes

Capture a stable baseline frame after positioning the headband. Keep the position and optical settings fixed when measuring subsequent frames. Construct a calibration with the [coefficients and path lengths for the selected channel](api.md#hemoglobin), then pass each measurement and the baseline to `estimate()`.

```python
from mendi_link import Frame, HemoglobinCalibration


def left_channel_change(
    frame: Frame, baseline: Frame, calibration: HemoglobinCalibration
) -> tuple[float, float]:
    change = calibration.estimate(frame, baseline=baseline, channel="left")
    return change.delta_hbo_um, change.delta_hbr_um
```

If a frame raises `ValueError` because corrected intensity is nonpositive, inspect IR, red, and ambient counts on that channel and capture a new baseline once contact is stable. See [how the estimator works](explanation/measurements.md#hemoglobin-estimation).

To capture and print the changes from a terminal, use the [CLI example](how-to/hemoglobin-cli.md).
