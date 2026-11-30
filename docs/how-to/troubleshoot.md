---
title: Troubleshoot a capture
description: Diagnose discovery, streaming, and estimation failures.
sidebar_position: 6
---

# Troubleshoot a capture

## The scan finds no headband

Power on the headband, move it near the adapter, close any app holding its connection, and check Bluetooth access for your Python process. To see which advertisements match, run this script.

```python
import asyncio
from mendi_link import discover

async def main():
    for device in await discover(timeout=15):
        print(device.name, device.address)

asyncio.run(main())
```

An empty result means the scan saw no matching advertisement. If several appear, pass the desired device from the result list to `connect(device)`. A service-validation error means the connected peripheral lacks the V4 service.

## The headband connects but no optical frames arrive

A successful battery read verifies the connection. A snapshot with zero optical fields can occur while the sensor is idle. Try [requested capture](../optical-data.md), then inspect the raw counts for the chosen detector. The CSV tool skips samples when either corrected intensity is zero or negative.

## A stream times out or disconnects

A connected peripheral can stay silent. Apply an application deadline with `asyncio.timeout()`. A disconnect ends iteration, so check the sample count before accepting a capture. Exit both context managers before opening a fresh session. A second subscription on the same connection raises `RuntimeError`.

## The estimator rejects a reading

Check both frames. Each detector needs positive infrared and red counts after ambient subtraction. If the error occurs when creating the calibration, check the six parameters against the [API reference](../api.md#hemoglobin).
