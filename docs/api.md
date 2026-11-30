---
title: Python API reference
description: Public Python signatures, data types, units, and errors.
sidebar_position: 6
---

# API reference

Import the public API from `mendi_link`.

## Discovery and connection

| API | Behavior |
| --- | --- |
| `await discover(timeout=10.0)` | Returns a list of Bleak devices matching the V4 service UUID or a name beginning with “Mendi”. Returns an empty list if none match. |
| `async with connect(device=None, *, timeout=10.0) as headband` | Yields a connected `Mendi` session. Accepts a discovered device, a Bluetooth address (a device UUID on macOS), or automatic selection. Automatic discovery raises `TimeoutError` if no advertisement matches. A device without the V4 service raises `ValueError`. |

The connection timeout configures discovery and is passed to Bleak. Use `asyncio.timeout()` around the operation when you need an overall deadline.

## Mendi session

| Method | Returns or yields |
| --- | --- |
| `await headband.battery()` | A `Battery` decoded from ABB4. |
| `await headband.frame()` | The current ABB1 snapshot as a protobuf `Frame`. |
| `headband.frames(capacity=128, *, request_optical=False)` | Asynchronous context manager yielding an asynchronous iterator of `Frame`. A nonpositive capacity raises `ValueError`. A second active subscription on the same session raises `RuntimeError`. |

Use one consumer per iterator. The buffer drops the oldest pending frame when full. Disconnection ends iteration. With `request_optical=True`, the client also subscribes to ABB4 and cycles ABB5 notifications. Any ABB1 frame can be yielded, including a frame with motion and temperature alone.

Bleak errors propagate. Invalid protobuf wire data raises `google.protobuf.message.DecodeError`.

## Battery

| Member | Meaning |
| --- | --- |
| `voltage_mv` | Voltage in millivolts. |
| `charging`, `usb_connected` | Boolean status flags. |
| `percentage` | Rounded linear estimate from 3600 mV (0%) to 4100 mV (100%), clamped to 0–100%. |
| `Battery.decode(payload)` | Decodes raw ABB4 bytes. An absent or zero voltage raises `ValueError`. |

For example, ABB4 bytes `08 90 20 10 01 18 01` decode to the following battery fields:

```json
{
  "voltage_mv": 4112,
  "charging": true,
  "usb_connected": true
}
```

## Frame

| Fields | Units |
| --- | --- |
| `acc_x`, `acc_y`, `acc_z` | Raw accelerometer counts. |
| `ang_x`, `ang_y`, `ang_z` | Raw gyroscope counts. |
| `temperature_c` | Degrees Celsius as reported by the headband. |
| `ir_left`, `red_left`, `ambient_left` and their `_right` and `_pulse` counterparts | Raw optical counts. |

Omitted protobuf fields read as zero. `frame.ListFields()` lists non-default fields. For proto3 scalar fields, zero and omission are indistinguishable.

## Hemoglobin

| API | Meaning |
| --- | --- |
| `HemoglobinCalibration(*, ir_hbo, ir_hbr, red_hbo, red_hbr, ir_path_cm, red_path_cm)` | Four decadic molar extinction coefficients in M⁻¹ cm⁻¹ and two effective optical path lengths in cm. Coefficients must be finite and nonnegative and allow the two hemoglobin species to be distinguished. Path lengths must be finite and positive. |
| `calibration.estimate(frame, *, baseline, channel="left")` | Returns a `HemoglobinChange` for `left`, `right`, or `pulse`. An invalid channel or unusable optical readings raise `ValueError`. |
| `HemoglobinChange.delta_hbo_um`, `HemoglobinChange.delta_hbr_um` | Estimated concentration changes in µmol/L relative to `baseline`. |
