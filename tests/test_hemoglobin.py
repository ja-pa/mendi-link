import unittest
from dataclasses import replace

from mendi_link import Frame, HemoglobinCalibration


class HemoglobinTests(unittest.TestCase):
    calibration = HemoglobinCalibration(
        ir_hbo=1000, ir_hbr=400, red_hbo=200, red_hbr=1200,
        ir_path_cm=12, red_path_cm=9,
    )

    def test_recovers_known_concentration_changes(self):
        baseline = Frame(ir_right=1_010_000, red_right=1_010_000, ambient_right=10_000)
        # Forward model for +8 µM HbO and -3 µM HbR, with changed ambient light.
        ir = round(1_000_000 * 10 ** (-12 * (1000 * 8e-6 + 400 * -3e-6)))
        red = round(1_000_000 * 10 ** (-9 * (200 * 8e-6 + 1200 * -3e-6)))
        frame = Frame(ir_right=ir + 50_000, red_right=red + 50_000, ambient_right=50_000)
        change = self.calibration.estimate(frame, baseline=baseline, channel="right")
        self.assertAlmostEqual(change.delta_hbo_um, 8, places=3)
        self.assertAlmostEqual(change.delta_hbr_um, -3, places=3)

    def test_baseline_has_zero_change(self):
        baseline = Frame(ir_left=100, red_left=50, ambient_left=10)
        change = self.calibration.estimate(baseline, baseline=baseline)
        self.assertEqual((change.delta_hbo_um, change.delta_hbr_um), (0, 0))

    def test_rejects_missing_or_unusable_optical_data(self):
        valid = Frame(ir_left=100, red_left=50, ambient_left=10)
        for invalid in (Frame(), Frame(ir_left=100, red_left=50, ambient_left=50)):
            with self.assertRaisesRegex(ValueError, "positive IR and red"):
                self.calibration.estimate(invalid, baseline=valid)
            with self.assertRaisesRegex(ValueError, "positive IR and red"):
                self.calibration.estimate(valid, baseline=invalid)

    def test_rejects_invalid_calibration(self):
        for invalid in (
            {"ir_path_cm": 0},
            {"red_path_cm": float("inf")},
            {"ir_hbr": float("nan")},
            {"red_hbo": 1000, "red_hbr": 400},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                replace(self.calibration, **invalid)
