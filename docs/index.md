---
title: Mendi V4 developer guide
description: Choose a tutorial or guide for the equipment you have.
sidebar_position: 1
---

# Mendi V4 developer guide

mendi-link connects Python applications to a Mendi V4 headband over Bluetooth LE. Read battery status, motion, temperature, and optical counts, or use recorded counts to estimate changes in hemoglobin.

| What do you have? | Start here | Result |
| --- | --- | --- |
| Python 3.11 or later | [Run an offline measurement](tutorials/hemoglobin.md) | Check a calculation with synthetic data. |
| A headband and a BLE adapter | [Read your first headband](quickstart.md) | Verify a connection and read battery voltage. |
| A working connection | [Capture optical samples](optical-data.md) | Read infrared, red, and ambient counts together. |
| Calibration for a detector | [Record changes as CSV](how-to/hemoglobin-cli.md) | Save baseline-relative HbO and HbR in µmol/L. |

Look up signatures and sensor fields in the [Python API](api.md). For the path from a notification to a concentration change, read [How a measurement is formed](explanation/measurements.md).
