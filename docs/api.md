---
title: Python API reference
description: Look up public calls, fields, units, and errors.
sidebar_position: 7
---

# Python API reference

Import these names from `mendi_link`. Connection and subscription lifetimes use asynchronous context managers.

| Operation | Return value and behavior |
| --- | --- |
| `await discover(timeout=10.0)` | List of Bleak devices advertising the service UUID or a name beginning with Mendi (case-insensitive). An empty list is valid. |
| `async with connect(device=None, *, timeout=10.0) as headband` | Yields a `Mendi` session. Accepts a discovered device, address string (UUID on macOS), or the first match when omitted. Timeout is in seconds for discovery and is also passed to Bleak. |
| `await headband.battery()` | A frozen `Battery` record. `Battery.decode(payload)` accepts serialized ADC bytes and raises `ValueError` for absent or zero voltage. |
| `await headband.frame()` | One decoded `Frame` snapshot from ABB1. |
| `async with headband.frames(capacity=128, *, request_optical=False, request_pause=2.0) as frames` | Async iterator of decoded frames. Capacity must be positive. When full, the queue drops its oldest pending item. Use one subscription and consumer per connection. |

Automatic discovery raises `TimeoutError` if it finds no match. A missing V4 service raises `ValueError`. BLE operations can raise Bleak errors, and malformed protobuf bytes can raise `google.protobuf.message.DecodeError`.

## Battery

`voltage_mv` is an integer in millivolts. `charging` and `usb_connected` are separate Boolean status flags. The integer `percentage` property rounds a linear voltage estimate between 3600 mV (0%) and 4100 mV (100%) and clamps it to those limits.

## Frame

| Field names | Representation |
| --- | --- |
| `acc_x`, `acc_y`, `acc_z` | Signed accelerometer counts |
| `ang_x`, `ang_y`, `ang_z` | Signed angular motion counts |
| `temperature_c` | Floating-point degrees Celsius |
| `ir_left`, `red_left`, `ambient_left` | Signed optical counts at the left detector |
| `ir_right`, `red_right`, `ambient_right` | Corresponding counts at the right detector |
| `ir_pulse`, `red_pulse`, `ambient_pulse` | Corresponding counts at the pulse detector |

Omitted scalar fields decode to zero. Field numbers and wire types are defined in the [protobuf schema](source://protocol/mendi_v4.proto).

## Hemoglobin

`HemoglobinCalibration(*, ir_hbo, ir_hbr, red_hbo, red_hbr, ir_path_cm, red_path_cm)` takes six keyword-only numbers. Coefficients must be finite and nonnegative. Their matrix must distinguish the two species. Both path lengths must be finite and positive.

`calibration.estimate(frame, *, baseline, channel="left")` returns a frozen `HemoglobinChange` with floating-point `delta_hbo_um` and `delta_hbr_um` in µmol/L. Accepted channels are `left`, `right`, and `pulse`. Invalid channels or nonpositive corrected intensities in either frame raise `ValueError`. See [the offline example](tutorials/hemoglobin.md) for a reproducible calculation.
