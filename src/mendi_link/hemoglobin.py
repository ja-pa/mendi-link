"""Baseline-relative hemoglobin estimates from dual-wavelength optical counts.

Implements the continuous-wave Modified Beer-Lambert Law (MBLL) across two
optical wavelengths (infrared and red) with per-frame ambient light subtraction.
"""

from dataclasses import dataclass
from math import isclose, isfinite, log10
from typing import Literal

from .mendi_v4_pb2 import Frame


@dataclass(frozen=True, slots=True)
class HemoglobinChange:
    """Estimated concentration changes in oxygenated and deoxygenated hemoglobin.

    Values represent relative changes (Δc) from a reference baseline frame rather
    than absolute tissue concentrations.

    Attributes:
        delta_hbo_um: Change in oxygenated hemoglobin (ΔHbO₂) in micromoles per
            litre (µmol/L, or µM). Positive values indicate an increase relative
            to the baseline frame.
        delta_hbr_um: Change in deoxygenated hemoglobin (ΔHbR) in micromoles per
            litre (µmol/L, or µM). Positive values indicate an increase relative
            to the baseline frame.
    """

    delta_hbo_um: float
    delta_hbr_um: float


@dataclass(frozen=True, slots=True, kw_only=True)
class HemoglobinCalibration:
    """Optical calibration parameters for Modified Beer-Lambert Law estimation.

    All six fields are keyword-only and validated on construction. Extinction
    coefficients must use the **decadic** (base-10) convention matching
    ``log10(I_baseline / I_current)``. Effective path lengths equal the physical
    source-detector separation multiplied by the wavelength-specific differential
    pathlength factor (``L = d * DPF``).

    Attributes:
        ir_hbo: Decadic molar extinction coefficient of HbO₂ at the infrared LED
            wavelength, in M⁻¹ cm⁻¹.
        ir_hbr: Decadic molar extinction coefficient of HbR at the infrared LED
            wavelength, in M⁻¹ cm⁻¹.
        red_hbo: Decadic molar extinction coefficient of HbO₂ at the red LED
            wavelength, in M⁻¹ cm⁻¹.
        red_hbr: Decadic molar extinction coefficient of HbR at the red LED
            wavelength, in M⁻¹ cm⁻¹.
        ir_path_cm: Effective optical path length at the infrared wavelength for
            the target detector channel, in centimetres (cm).
        red_path_cm: Effective optical path length at the red wavelength for the
            target detector channel, in centimetres (cm).

    Raises:
        ValueError: If any extinction coefficient is negative or non-finite, if
            either path length is non-positive or non-finite, or if the 2x2
            extinction matrix is singular (cannot separate HbO₂ from HbR).
    """

    ir_hbo: float
    ir_hbr: float
    red_hbo: float
    red_hbr: float
    ir_path_cm: float
    red_path_cm: float

    def __post_init__(self) -> None:
        coefficients = (self.ir_hbo, self.ir_hbr, self.red_hbo, self.red_hbr)
        if any(not isfinite(value) or value < 0 for value in coefficients):
            raise ValueError("Extinction coefficients must be finite and nonnegative")
        if any(not isfinite(value) or value <= 0 for value in (self.ir_path_cm, self.red_path_cm)):
            raise ValueError("Effective path lengths must be finite and positive")
        diagonal = self.ir_hbo * self.red_hbr
        cross = self.ir_hbr * self.red_hbo
        if not isfinite(diagonal) or not isfinite(cross) or isclose(diagonal, cross):
            raise ValueError("Extinction coefficients must separate HbO from HbR")

    def estimate(
        self,
        frame: Frame,
        *,
        baseline: Frame,
        channel: Literal["left", "right", "pulse"] = "left",
    ) -> HemoglobinChange:
        """Estimate ΔHbO and ΔHbR relative to ``baseline`` for a detector channel.

        For both ``baseline`` and ``frame``, subtracts the channel's ``ambient_*``
        dark count from ``ir_*`` and ``red_*``, computes decadic optical density
        changes ``ΔOD = log10(I_baseline / I_current)`` normalized by effective
        path length, and solves the 2x2 linear system for ``delta_hbo_um`` and
        ``delta_hbr_um`` in µmol/L.

        Args:
            frame: Current measurement :class:`Frame`.
            baseline: Reference :class:`Frame` recorded under identical optode
                placement and LED drive settings.
            channel: Detector site to evaluate: ``"left"`` (left prefrontal),
                ``"right"`` (right prefrontal), or ``"pulse"`` (auxiliary pulse
                channel).

        Returns:
            Immutable :class:`HemoglobinChange` containing ``delta_hbo_um`` and
            ``delta_hbr_um`` in µmol/L (µM).

        Raises:
            ValueError: If ``channel`` is not ``"left"``, ``"right"``, or ``"pulse"``,
                or if ambient-corrected IR or red counts in either ``frame`` or
                ``baseline`` are zero or negative.

        Examples:
            ```python
            from mendi_link import Frame, HemoglobinCalibration

            calibration = HemoglobinCalibration(
                ir_hbo=1000.0,
                ir_hbr=0.0,
                red_hbo=0.0,
                red_hbr=1000.0,
                ir_path_cm=10.0,
                red_path_cm=10.0,
            )
            baseline = Frame(ir_left=1100, red_left=1100, ambient_left=100)
            sample = Frame(ir_left=200, red_left=1100, ambient_left=100)
            change = calibration.estimate(sample, baseline=baseline, channel="left")
            assert round(change.delta_hbo_um, 1) == 100.0
            ```
        """
        if channel not in ("left", "right", "pulse"):
            raise ValueError("channel must be 'left', 'right', or 'pulse'")

        ir, red = _intensities(frame, channel)
        baseline_ir, baseline_red = _intensities(baseline, channel)
        ir_change = log10(baseline_ir / ir) / self.ir_path_cm
        red_change = log10(baseline_red / red) / self.red_path_cm
        determinant = self.ir_hbo * self.red_hbr - self.ir_hbr * self.red_hbo
        return HemoglobinChange(
            delta_hbo_um=1e6 * (ir_change * self.red_hbr - red_change * self.ir_hbr) / determinant,
            delta_hbr_um=1e6 * (self.ir_hbo * red_change - self.red_hbo * ir_change) / determinant,
        )


def _intensities(frame: Frame, channel: str) -> tuple[int, int]:
    """Return ambient-corrected (ir, red) counts, requiring both to be strictly positive."""
    ambient = getattr(frame, f"ambient_{channel}")
    ir = getattr(frame, f"ir_{channel}") - ambient
    red = getattr(frame, f"red_{channel}") - ambient
    if ir <= 0 or red <= 0:
        raise ValueError(f"The {channel} channel requires positive IR and red readings after ambient subtraction")
    return ir, red
