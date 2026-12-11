"""Compare Mendi V4 optical delivery modes without changing firmware settings."""

import argparse
import asyncio
import csv
from contextlib import AsyncExitStack, suppress
from pathlib import Path
from statistics import median
from time import perf_counter

from bleak import BleakClient
from mendi_link import Frame, discover
from mendi_link.client import ADC, DIAGNOSTICS, FRAME

MODES = ("passive", "held", "requested", "read")
FIELDS = tuple(field.name for field in Frame.DESCRIPTOR.fields)
OPTICAL = tuple(f"{kind}_{side}" for side in ("left", "right")
                for kind in ("ir", "red", "ambient"))


async def probe(device, mode, seconds, writer):
    seen = asyncio.Event()
    start = perf_counter()
    previous = None
    valid_times = []
    total = valid_count = 0

    def receive(_, payload):
        nonlocal previous, total, valid_count
        stamp = perf_counter() - start
        frame = Frame.FromString(bytes(payload))
        optical = tuple(getattr(frame, name) for name in OPTICAL)
        valid = all(min(optical[i:i + 2]) > optical[i + 2] for i in (0, 3))
        repeat = optical == previous
        previous = optical
        total += 1
        valid_count += valid
        if valid and not repeat:
            valid_times.append(stamp)
        writer.writerow((mode, stamp, int(valid), int(repeat),
                         *(getattr(frame, name) for name in FIELDS)))
        seen.set()

    def ignore(*_):
        pass

    async with BleakClient(device, timeout=12) as client, AsyncExitStack() as stack:
        async def subscribe(uuid, callback):
            await client.start_notify(uuid, callback)
            stack.push_async_callback(client.stop_notify, uuid)

        await subscribe(FRAME, ignore if mode == "read" else receive)
        if mode != "passive":
            await subscribe(ADC, ignore)
        if mode in ("held", "read"):
            await subscribe(DIAGNOSTICS, ignore)
        deadline = perf_counter() + seconds
        if mode in ("passive", "held"):
            await asyncio.sleep(seconds)
        elif mode == "read":
            with suppress(TimeoutError):
                async with asyncio.timeout(seconds):
                    while True:
                        receive(None, await client.read_gatt_char(FRAME, use_cached=False))
                        await asyncio.sleep(0.025)
        else:
            while perf_counter() < deadline:
                seen.clear()
                await client.start_notify(DIAGNOSTICS, ignore)
                try:
                    with suppress(TimeoutError):
                        await asyncio.wait_for(seen.wait(), 3)
                finally:
                    await client.stop_notify(DIAGNOSTICS)
                await asyncio.sleep(0.02)

    summarize(mode, total, valid_count, valid_times)


def summarize(mode, total, valid_count, valid_times):
    gaps = [b - a for a, b in zip(valid_times, valid_times[1:])]
    interval = f"{median(gaps):.3f} s" if gaps else "unavailable"
    print(f"{mode}: {total} frames, {valid_count} bilateral, "
          f"{len(valid_times)} optically changed, median interval {interval}", flush=True)


async def run(output, seconds, address):
    devices = [d for d in await discover(5) if not address or d.address.lower() == address.lower()]
    if len(devices) != 1:
        raise RuntimeError(f"Expected one matching Mendi, found {len(devices)}. Use --address to select.")
    with output.open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("mode", "elapsed_seconds", "bilateral_valid", "exact_repeat", *FIELDS))
        for mode in MODES:
            await probe(devices[0], mode, seconds, writer)
            file.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--address")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 300:
        parser.error("--seconds must be between 1 and 300")
    asyncio.run(run(args.output, args.seconds, args.address))


if __name__ == "__main__":
    main()
