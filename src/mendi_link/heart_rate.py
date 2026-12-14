"""Experimental optical pulse rate estimation from timed Mendi V4 frames."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from ._signal import hann, recent_window, spectrum
from .client import TimedFrame

# Tenths of a beat/min. Include a margin to reject out-of-band maxima.
_RATES = range(360, 1721, 5)


@dataclass(frozen=True, slots=True)
class HeartRateEstimate:
    """Optical pulse estimate over a short window, not individual beat times."""

    bpm: float
    agreeing_channels: int
    window_seconds: float


def _peak(
    values: list[int], span: float, taper: list[float], threshold: float
) -> float | None:
    if min(values) <= 0 or min(values) == max(values):
        return None
    power = spectrum(_RATES, values, span, taper)
    peak = max(range(len(power)), key=power.__getitem__)
    rate = _RATES[peak] / 10
    if not 43 <= rate <= 165 or power[peak] <= 0:
        return None
    # Ignore tiny sidelobes from baseline drift and unrelated high frequencies.
    mean = fmean(values)
    if power[peak] < 0.01**2 * len(values) * sum((v - mean) ** 2 for v in values):
        return None
    # Require concentrated power within +/- 6 BPM and no strong competing peak.
    if sum(power[peak - 12 : peak + 13]) < threshold * sum(power):
        return None
    if max(p for i, p in enumerate(power) if abs(i - peak) > 12) >= 0.85 * power[peak]:
        return None
    return rate


def estimate_heart_rate(samples: Sequence[TimedFrame]) -> HeartRateEstimate | None:
    """Estimate pulse BPM from the last 16 seconds of one uninterrupted stream.

    Both ambient-corrected pulse wavelengths and at least one forehead IR
    channel must agree. Returns None when timing or signal checks fail.
    Shared motion can mimic a pulse. For exploratory use only.
    """
    current = recent_window(samples, 16)
    if current is None:
        return None
    window, span = current
    taper = hann(len(window))

    def channel(key: str, side: str, threshold: float) -> float | None:
        values = [
            getattr(s.frame, key + "_" + side) - getattr(s.frame, "ambient_" + side)
            for s in window
        ]
        return _peak(values, span, taper, threshold)

    ir = channel("ir", "pulse", 0.45)
    red = channel("red", "pulse", 0.45)
    if ir is None or red is None or abs(ir - red) > 3:
        return None
    bpm = (ir + red) / 2
    matches = 0
    for side in ("left", "right"):
        frontal = channel("ir", side, 0.25)
        if frontal is not None and abs(frontal - bpm) <= 3:
            matches += 1
    if not matches:
        return None
    return HeartRateEstimate(bpm, 2 + matches, span)
