"""Print baseline-relative HbO and HbR changes from Mendi V4 frames."""

import argparse
import asyncio
import sys
import tomllib
from contextlib import AsyncExitStack
from pathlib import Path

from bleak.exc import BleakError
from google.protobuf.message import DecodeError

from mendi_link import Frame, HemoglobinCalibration, HemoglobinChange, connect


def print_change(change: HemoglobinChange) -> None:
    """Write a single signed CSV row (delta_hbo_um,delta_hbr_um) to stdout."""
    print(f"{change.delta_hbo_um:+.2f},{change.delta_hbr_um:+.2f}", flush=True)


def demo() -> None:
    """Run an offline verification sample with known +8.00/-3.00 µM changes."""
    calibration = HemoglobinCalibration(
        ir_hbo=1000, ir_hbr=400, red_hbo=200, red_hbr=1200,
        ir_path_cm=12, red_path_cm=9,
    )
    baseline = Frame(ir_left=1_010_000, red_left=1_010_000, ambient_left=10_000)
    current = Frame(
        ir_left=50_000 + round(1_000_000 * 10 ** -0.0816),
        red_left=50_000 + round(1_000_000 * 10 ** 0.018),
        ambient_left=50_000,
    )
    print("delta_hbo_um,delta_hbr_um")
    print_change(calibration.estimate(current, baseline=baseline))


async def next_estimate(frames, calibration, channel, baseline=None):
    """Return the next usable (frame, change) pair within 20s, skipping invalid frames."""
    async with asyncio.timeout(20):
        async for frame in frames:
            reference = frame if baseline is None else baseline
            try:
                change = calibration.estimate(frame, baseline=reference, channel=channel)
            except ValueError:
                continue
            return frame, change
    raise RuntimeError("The frame stream ended")


async def stream(calibration, channel, samples, passive):
    """Connect to a headband, capture a baseline frame, and stream CSV estimates."""
    async with AsyncExitStack() as stack:
        async with asyncio.timeout(25):
            headband = await stack.enter_async_context(connect())
            frames = await stack.enter_async_context(headband.frames(request_optical=not passive))
        baseline, _ = await next_estimate(frames, calibration, channel)
        print("delta_hbo_um,delta_hbr_um", flush=True)
        for _ in range(samples):
            _, change = await next_estimate(frames, calibration, channel, baseline)
            print_change(change)


def main() -> int:
    """Parse CLI arguments, load TOML calibration if live, and execute capture."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Use synthetic frames without Bluetooth")
    mode.add_argument("--calibration", type=Path, help="TOML file with optical calibration")
    parser.add_argument("--channel", choices=("left", "right", "pulse"), default="left")
    parser.add_argument("--samples", type=int, default=5, help="Number of estimates to print")
    parser.add_argument("--passive", action="store_true", help="Use passive ABB1 notifications")
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    if args.demo:
        demo()
        return 0

    try:
        with args.calibration.open("rb") as config:
            coefficients = tomllib.load(config)["calibration"]
        if not isinstance(coefficients, dict) or any(
            type(value) not in (int, float) for value in coefficients.values()
        ):
            raise ValueError("Expected a [calibration] table containing numbers")
        calibration = HemoglobinCalibration(**coefficients)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.error(f"invalid calibration file: {error}")

    try:
        asyncio.run(stream(calibration, args.channel, args.samples, args.passive))
    except TimeoutError:
        print("Timed out while connecting or waiting for usable optical frames.", file=sys.stderr)
        return 1
    except (BleakError, DecodeError, OSError, RuntimeError, ValueError) as error:
        print(f"Capture failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
