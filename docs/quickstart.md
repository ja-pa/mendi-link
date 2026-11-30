---
title: Quick start
description: Install the release wheel and read a battery and sensor snapshot.
sidebar_position: 2
---

# Quick start

You need Python 3.11 or later, a Bluetooth LE adapter, and a powered-on Mendi V4 headband in range. Close the Mendi app if it is connected to the headband.

## Install the release wheel

Download the wheel from [GitHub Releases](https://github.com/ja-pa/mendi-link/releases). Run this command from the download directory, using the filename shown on the release page:

```sh
python -m pip install mendi_link-0.1.3-py3-none-any.whl
```

## Read a battery and a snapshot

Save the following program as `read_headband.py`:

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

Run the program:

```sh
python read_headband.py
```

The first line shows battery voltage and estimated charge. The second shows headband temperature and one raw accelerometer count. The connection closes when its context exits. See [the troubleshooting guide](how-to/troubleshoot.md) if the scan times out, or [capture optical data](optical-data.md) when you're ready to subscribe.
