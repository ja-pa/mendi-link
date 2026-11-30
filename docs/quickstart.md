---
title: Read your first headband
description: Verify a Bluetooth connection with two device reads.
sidebar_position: 2
---

# Read your first headband

Use Python 3.11 or later, a Bluetooth LE adapter, and a powered-on V4 in range. Close the phone app if it holds the headband connection.

## Install the release wheel

Download the wheel from the [0.1.4 release](https://github.com/ja-pa/mendi-link/releases/tag/v0.1.4). From its download directory run:

```sh
python -m pip install mendi_link-0.1.4-py3-none-any.whl
```

## Read a battery and a snapshot

Save this program as `read_headband.py`. The outer deadline covers discovery, connection, and both reads.

```python
import asyncio
from mendi_link import connect

async def main():
    async with asyncio.timeout(25):
        async with connect() as headband:
            power = await headband.battery()
            print(f"Battery: {power.voltage_mv} mV (about {power.percentage}%)")
            frame = await headband.frame()
            print(f"Temperature: {frame.temperature_c:.1f} °C")

asyncio.run(main())
```

Run `python read_headband.py`. Two lines followed by a return to the shell indicate that both reads completed and the context manager released the connection. Optical fields can be zero in an idle snapshot. Continue with [optical capture](optical-data.md) to receive live readings.
