# Optical data

## Receive live frames

Use `frames()` for passive ABB1 notifications. On the Mendi V4 headband tested on Windows, enabling ABB5 notifications prompted an ABB1 optical frame. Select `request_optical=True` to repeat that sequence. The client keeps ABB4 notifications enabled during the session. For each request it enables ABB5 notifications, waits up to three seconds for ABB1, stops the ABB5 subscription, and waits two seconds before repeating. ABB5 itself carries diagnostics.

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

Use one consumer per subscription. When the buffer fills, the next frame replaces the oldest pending frame. Disconnecting ends iteration. A connected headband can stay silent, so use a deadline when the application needs one.

## Estimate HbO and HbR changes

`HemoglobinCalibration` uses the [modified Beer–Lambert law](https://doi.org/10.1088/0031-9155/33/12/008) to estimate changes in oxygenated hemoglobin (HbO) and deoxygenated hemoglobin (HbR) relative to a baseline. Use a stable baseline from the same channel, headband position, and optical settings as the measurement.

Supply decadic molar extinction coefficients (M⁻¹ cm⁻¹) for both wavelengths and chromophores and effective optical path lengths (cm) for the selected channel. The V4 schema does not provide those calibration values, so the library requires them from the caller.

```python
from mendi_link import Frame, HemoglobinCalibration


def left_channel_change(
    frame: Frame, baseline: Frame, calibration: HemoglobinCalibration
) -> tuple[float, float]:
    change = calibration.estimate(frame, baseline=baseline, channel="left")
    return change.delta_hbo_um, change.delta_hbr_um
```

The estimator subtracts ambient counts from IR and red separately in each frame, computes `log10(baseline / current)` for each corrected intensity, and solves for the two changes in µmol/L. Nonpositive corrected counts raise `ValueError`. Motion, poor contact, and changes in LED intensity can affect results. The conversion has been tested against known synthetic inputs. Its accuracy on Mendi hardware has yet to be validated against reference measurements.
