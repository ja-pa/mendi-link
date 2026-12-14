"""Shared timing checks and spectral analysis for experimental estimates."""

import itertools
from collections.abc import Sequence
from math import cos, pi
from statistics import fmean

from .client import TimedFrame


def recent_window(
    samples: Sequence[TimedFrame], seconds: int
) -> tuple[list[TimedFrame], float] | None:
    if not samples:
        return None
    end = samples[-1].received_ns
    window = []
    for sample in reversed(samples):
        if end - sample.received_ns > seconds * 1_000_000_000:
            break
        window.append(sample)
    window.reverse()
    span = (end - window[0].received_ns) / 1e9
    n = len(window)
    if span < seconds - 1 or (n - 1) / span < 10:
        return None
    for previous, current in itertools.pairwise(window):
        if (
            current.sequence_number != previous.sequence_number + 1
            or current.queue_dropped_total != previous.queue_dropped_total
            or not 0 <= current.received_ns - previous.received_ns <= 400_000_000
        ):
            return None

    # BLE notifications may arrive in bursts. Use uniform sample spacing
    # across the measured span, without interpolating across missing frames.
    return window, span


def hann(n: int) -> list[float]:
    return [0.5 - 0.5 * cos(2 * pi * i / (n - 1)) for i in range(n)]


def spectrum(
    rates: range, values: list[int], span: float, taper: list[float]
) -> list[float]:
    """Linearly detrend, Hann window and evaluate Goertzel power on each bin."""
    n = len(values)
    mid = (n - 1) / 2
    mean = fmean(values)
    slope = sum((i - mid) * v for i, v in enumerate(values)) * 12 / (n * (n * n - 1))
    signal = [(v - mean - slope * (i - mid)) * taper[i] for i, v in enumerate(values)]
    power = []
    for rate in rates:
        coeff = 2 * cos(2 * pi * rate * span / (600 * (n - 1)))
        a = b = 0.0
        for value in signal:
            a, b = value + coeff * a - b, a
        power.append(a * a + b * b - coeff * a * b)
    return power
