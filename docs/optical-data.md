---
title: Capture optical samples
description: Collect a bounded batch of usable optical readings.
sidebar_position: 4
---

# Capture optical samples

After [verifying the connection](quickstart.md), save this as `capture.py` and run `python capture.py`. Keep headband contact steady. Each output row contains raw infrared, red, and ambient counts from the left detector.

```python
import asyncio
from mendi_link import connect

async def main():
    async with asyncio.timeout(60):
        async with connect() as headband:
            async with headband.frames(request_optical=True) as frames:
                count = 0
                print("ir_left,red_left,ambient_left")
                async for frame in frames:
                    if min(frame.ir_left, frame.red_left) <= frame.ambient_left:
                        continue
                    print(f"{frame.ir_left},{frame.red_left},{frame.ambient_left}")
                    count += 1
                    if count == 5:
                        return
                raise RuntimeError(f"Disconnected after {count} usable samples")

asyncio.run(main())
```

The filter requires positive counts at both wavelengths after subtracting ambient light. The deadline includes time spent waiting for usable frames. Use `headband.frames()` for a device already streaming continuously. To convert readings into concentration changes, follow [Record changes as CSV](how-to/hemoglobin-cli.md).
