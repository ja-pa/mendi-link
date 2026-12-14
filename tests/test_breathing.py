import math
import random
import unittest
from dataclasses import replace

from mendi_link import Frame, TimedFrame, estimate_breathing_rate


def samples(rates=(13, 13, 13), amplitude=100, noise=4):
    rng = random.Random(72)
    result = []
    for i in range(1201):
        xyz = [
            round(amplitude * math.sin(math.tau * i * rate / 1200))
            + rng.randint(-noise, noise)
            for rate in rates
        ]
        frame = Frame(acc_x=xyz[0], acc_y=xyz[1], acc_z=16000 + xyz[2])
        result.append(TimedFrame(frame, i * 50_000_000, i + 1, 0))
    return result


class BreathingTests(unittest.TestCase):
    def test_fractional_rate_and_harmonic(self):
        data = samples((12.4, 24.8, 12.4))
        estimate = estimate_breathing_rate(data)
        self.assertAlmostEqual(estimate.breaths_per_minute, 12.4, delta=0.2)
        self.assertEqual(estimate.agreeing_axes, 2)
        self.assertEqual(estimate.window_seconds, 60)

    def test_latest_minute_and_bursty_delivery(self):
        data = samples()
        data = [
            replace(s, received_ns=s.received_ns // 100_000_000 * 100_000_000)
            for s in data
        ]
        earlier = replace(data[0], received_ns=-1)
        self.assertEqual(
            estimate_breathing_rate([earlier] + data).breaths_per_minute, 13
        )

    def test_insufficient_or_interrupted(self):
        data = samples()
        for bad in ([], data[:900], data[::4], data[:600] + data[601:]):
            self.assertIsNone(estimate_breathing_rate(bad))
        for change in (
            {"received_ns": 0},
            {"received_ns": 30_500_000_000},
            {"queue_dropped_total": 1},
        ):
            altered = data.copy()
            altered[600] = replace(data[600], **change)
            self.assertIsNone(estimate_breathing_rate(altered))

    def test_unreliable_motion(self):
        for data in (
            samples(amplitude=0, noise=0),
            samples(amplitude=0, noise=200),
            samples((7, 13, 19)),
            samples((40, 40, 40)),
            samples(amplitude=3000),
        ):
            self.assertIsNone(estimate_breathing_rate(data))
