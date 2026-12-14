import math
import random
import unittest
from dataclasses import replace

from mendi_link import Frame, TimedFrame, estimate_heart_rate


def samples(bpm=73, red=None, left=None, right=None):
    rng = random.Random(13)
    result = []
    for i in range(321):

        def wave(rate, i=i):
            return round(200 * math.sin(math.tau * i * rate / 1200))

        ambient = 600 + 2 * wave(110)
        frame = Frame(
            ir_pulse=30000 + ambient + wave(bpm) + rng.randint(-8, 8),
            red_pulse=10000 + ambient + wave(red if red is not None else bpm),
            ambient_pulse=ambient,
            ir_left=20000 + wave(left if left is not None else bpm),
            ir_right=20000 + wave(right if right is not None else bpm),
        )
        result.append(TimedFrame(frame, i * 50_000_000, i + 1, 0))
    return result


class HeartRateTests(unittest.TestCase):
    def test_corrected_pulse_and_one_forehead_channel(self):
        for rate in (51, 73, 112.5, 152):
            result = estimate_heart_rate(samples(rate, left=90))
            self.assertAlmostEqual(result.bpm, rate, delta=0.5)
            self.assertEqual(result.agreeing_channels, 3)
            self.assertEqual(result.window_seconds, 16)

    def test_recent_window_and_bursts(self):
        data = samples()
        data = [
            replace(s, received_ns=s.received_ns // 100_000_000 * 100_000_000)
            for s in data
        ]
        result = estimate_heart_rate([replace(data[0], received_ns=-1)] + data)
        self.assertEqual(result.agreeing_channels, 4)
        self.assertEqual(result.bpm, 73)

    def test_invalid_signal(self):
        for data in (
            samples(red=80),
            samples(red=0),
            samples(left=99, right=100),
            samples(190),
            samples(30),
        ):
            self.assertIsNone(estimate_heart_rate(data))
        data = samples()
        data[100].frame.ir_pulse = 0
        self.assertIsNone(estimate_heart_rate(data))

    def test_timing_and_losses(self):
        data = samples()
        for bad in ([], data[:150], data[:40] + data[41:]):
            self.assertIsNone(estimate_heart_rate(bad))
        data[-1] = replace(data[-1], queue_dropped_total=1)
        self.assertIsNone(estimate_heart_rate(data))

    def test_ambiguous_peaks(self):
        data = samples(75)
        for i, sample in enumerate(data):
            extra = round(200 * math.sin(math.tau * i * 105 / 1200))
            sample.frame.ir_pulse += extra
            sample.frame.red_pulse += extra
        self.assertIsNone(estimate_heart_rate(data))
