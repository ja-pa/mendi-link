"""Asynchronous Python client and fNIRS toolkit for Mendi V4 headbands.

``mendi_link`` connects Python 3.11+ applications to Mendi V4 headbands over
Bluetooth Low Energy (BLE) using `Bleak <https://bleak.readthedocs.io/>`_ and
decodes sensor telemetry defined by the V4 Protocol Buffers schema.

Public exports:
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

from .client import Battery, Mendi, TimedFrame, connect, discover
from .hemoglobin import HemoglobinCalibration, HemoglobinChange
from .mendi_v4_pb2 import Frame

__all__ = [
    "Battery",
    "Frame",
    "HemoglobinCalibration",
    "HemoglobinChange",
    "Mendi",
    "TimedFrame",
    "connect",
    "discover",
]
