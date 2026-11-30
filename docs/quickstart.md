# Quick start

You need Python 3.11 or later, a Bluetooth LE adapter, and a powered-on Mendi V4 headband in range. Close the Mendi app if it is connected to the headband.

Install from the project directory:

```sh
python -m pip install .
```

## Read a battery and a snapshot

```python
import asyncio

from mendi_link import connect


async def main():
    async with asyncio.timeout(25):
        async with connect() as headband:
            battery = await headband.battery()
            print(f"{battery.voltage_mv} mV, estimated {battery.percentage}%")

            frame = await headband.frame()
            print(f"{frame.temperature_c} °C, accelerometer X: {frame.acc_x}")


asyncio.run(main())
```

The connection closes when its context exits. A sensor snapshot can contain only motion and temperature when the optical sensor is idle. See [Optical data](optical-data.md) for live readings.

## Choose a headband

If several headbands are nearby, call `await discover()` inside your coroutine and inspect each device's `name` and `address`. Pass the chosen device to `connect(device)`. An empty list means the scan found no match. Check power, Bluetooth availability, range, and whether another app is still connected.
