"""Asynchronous Python client and fNIRS toolkit for Mendi V4 headbands.

``mendi_link`` connects Python 3.11+ applications to Mendi V4 headbands over
Bluetooth Low Energy (BLE) using `Bleak <https://bleak.readthedocs.io/>`_ and
decodes sensor telemetry defined by the V4 Protocol Buffers schema.

Public exports:
    - :func:`estimate_breathing_rate`: Experimental accelerometer rhythm estimate.
    - :class:`BreathingEstimate`: Candidate rate, axis agreement and duration.
    - :func:`estimate_heart_rate`: Experimental optical pulse estimate.
    - :class:`HeartRateEstimate`: Beats per minute and signal agreement.
    - :func:`discover`: Scan for nearby Mendi V4 advertisements.
    - :func:`connect`: Open an async context-managed :class:`Mendi` BLE session.
    - :class:`Mendi`: Read battery status, snapshots, or live frame streams.
    - :class:`TimedFrame`: Frame with host receipt time, sequence and queue losses.
    - :class:`Battery`: Decoded battery voltage, charge flags, and percentage.
    - :class:`Frame`: Generated Protocol Buffers message carrying IMU,
      temperature, and three-channel optical counts.
    - :class:`HemoglobinCalibration`: Modified Beer-Lambert Law (MBLL)
      calibration parameters and concentration-change estimator.
    - :class:`HemoglobinChange`: Baseline-relative changes in oxygenated
      (``delta_hbo_um``) and deoxygenated (``delta_hbr_um``) hemoglobin in µM.
"""

from .breathing import BreathingEstimate, estimate_breathing_rate
from .client import Battery, Mendi, TimedFrame, connect, discover
from .heart_rate import HeartRateEstimate, estimate_heart_rate
from .hemoglobin import HemoglobinCalibration, HemoglobinChange
from .mendi_v4_pb2 import Frame

__all__ = [
    "Battery",
    "BreathingEstimate",
    "Frame",
    "HeartRateEstimate",
    "HemoglobinCalibration",
    "HemoglobinChange",
    "Mendi",
    "TimedFrame",
    "connect",
    "discover",
    "estimate_breathing_rate",
    "estimate_heart_rate",
]
