"""Baseline-relative hemoglobin estimates from two optical wavelengths."""

from dataclasses import dataclass
from math import isclose, isfinite, log10
from typing import Literal

from .mendi_v4_pb2 import Frame


@dataclass(frozen=True, slots=True)
class HemoglobinChange:
    """Estimated changes in oxygenated and deoxygenated hemoglobin in µM."""

    delta_hbo_um: float
    delta_hbr_um: float


@dataclass(frozen=True, slots=True, kw_only=True)
class HemoglobinCalibration:
    """Decadic molar extinction coefficients (M⁻¹ cm⁻¹) and path lengths (cm).

    Use coefficients for the actual IR and red wavelengths. The effective path
    lengths account for scattering and apply to the selected detector channel.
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
        """Estimate the change from a baseline frame using modified Beer–Lambert."""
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
    ambient = getattr(frame, f"ambient_{channel}")
    ir = getattr(frame, f"ir_{channel}") - ambient
    red = getattr(frame, f"red_{channel}") - ambient
    if ir <= 0 or red <= 0:
        raise ValueError(f"The {channel} channel requires positive IR and red readings after ambient subtraction")
    return ir, red
