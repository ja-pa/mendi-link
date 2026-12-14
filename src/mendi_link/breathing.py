"""Experimental breathing rhythm estimation from headband motion."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from ._signal import hann, recent_window, spectrum
from .client import TimedFrame


@dataclass(frozen=True, slots=True)
class BreathingEstimate:
    """Experimental motion proxy, unvalidated against respiratory measurements.

    Attributes:
        breaths_per_minute: Dominant shared rhythm in the 6–28/min band.
        agreeing_axes: Number of axes with a strong peak near this rhythm.
        window_seconds: Actual time between first and last callback used.
    """

    breaths_per_minute: float
    agreeing_axes: int
    window_seconds: float


# Include a margin for identifying peaks clipped at either band edge.
_RATES = range(59, 282)  # tenths of a cycle per minute


def estimate_breathing_rate(samples: Sequence[TimedFrame]) -> BreathingEstimate | None:
    """Estimate a possible breathing rhythm from the latest minute of one stream.

    Supply consecutive frames in receipt order. Returns None for insufficient
    coverage, interrupted delivery, large movements or ambiguous rhythms.
    A periodic head movement can produce a false estimate. For experiments
    at rest only. Never use for medical monitoring or detecting apnea.
    """
    current = recent_window(samples, 60)
    if current is None:
        return None
    window, span = current
    n = len(window)
    axes = [
        [getattr(s.frame, key) for s in window] for key in ("acc_x", "acc_y", "acc_z")
    ]
    gravity_sq = sum(fmean(axis) ** 2 for axis in axes)
    if not gravity_sq or any(
        (max(a) - min(a)) ** 2 > 0.0625 * gravity_sq for a in axes
    ):
        return None
    taper = hann(n)
    spectra = []
    peaks = []
    for axis in axes:
        if max(axis) == min(axis):
            continue
        power = spectrum(_RATES, axis, span, taper)
        peak = max(range(len(power)), key=power.__getitem__)
        # Reject tiny spectral leakage from drift or fast motion outside the band.
        mean = fmean(axis)
        if power[peak] < 0.04**2 * n * sum((v - mean) ** 2 for v in axis):
            continue
        total = sum(power)
        if total <= 0 or sum(power[max(0, peak - 15) : peak + 16]) < 0.23 * total:
            continue
        spectra.append([v / power[peak] for v in power])
        peaks.append(peak)
    if len(peaks) < 2:
        return None
    # A third axis can be dominated by a harmonic. Give each axis one vote
    # before combining power so it cannot override two agreeing fundamentals.
    voters = [
        s for s, p in zip(spectra, peaks) if sum(abs(q - p) <= 12 for q in peaks) >= 2
    ]
    if len(voters) < 2:
        return None
    combined = [sum(bins) for bins in zip(*voters)]
    best = max(range(len(combined)), key=combined.__getitem__)
    agreeing = sum(abs(p - best) <= 12 for p in peaks)
    rate = _RATES[best] / 10
    rival = max(v for i, v in enumerate(combined) if abs(i - best) > 20)
    if agreeing < 2 or not 6 <= rate <= 28 or rival >= 0.85 * combined[best]:
        return None
    return BreathingEstimate(rate, agreeing, span)
