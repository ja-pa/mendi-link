---
title: Python API reference
description: Public Python signatures, data types, units, and errors.
sidebar_position: 6
---

# API reference

Import the public API from [`mendi_link`](source://src/mendi_link/__init__.py). Use the source links to jump to a definition, or see the [codebase guide](explanation/codebase.md) for how the modules fit together.

## Calls at a glance

| What you want to do | Python call | Result | Definition |
| --- | --- | --- | --- |
| Find nearby headbands | [`await discover()`](#discovery-and-connection) | List of matching BLE devices. | [`discover`](source://src/mendi_link/client.py#discover) |
| Open a BLE session | [`async with connect() as headband`](#discovery-and-connection) | A `Mendi` session that closes when the context exits. | [`connect`](source://src/mendi_link/client.py#connect) |
| Check power and USB status | [`await headband.battery()`](#battery) | Battery voltage, status flags, and a voltage-based charge estimate. | [`Mendi.battery`](source://src/mendi_link/client.py#Mendi.battery) |
| Read a sensor snapshot | [`await headband.frame()`](#mendi-session) | One `Frame` with motion, temperature, and any optical data present. | [`Mendi.frame`](source://src/mendi_link/client.py#Mendi.frame) |
| Collect live sensor frames | [`async with headband.frames(request_optical=True) as frames`](#mendi-session) | Async iterator over ABB1 frames, with extra BLE subscriptions to request optical frames. | [`Mendi.frames`](source://src/mendi_link/client.py#Mendi.frames) |
| Estimate hemoglobin changes | [`calibration.estimate(frame, baseline=baseline)`](#hemoglobin) | Estimated ΔHbO and ΔHbR for one optical channel in µmol/L. | [`HemoglobinCalibration.estimate`](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate) |

## Discovery and connection

| API | Behavior |
| --- | --- |
| `await discover(timeout=10.0)` | Returns a list of Bleak devices matching the V4 service UUID or a name beginning with “Mendi”. Returns an empty list if none match. |
| `async with connect(device=None, *, timeout=10.0) as headband` | Yields a connected `Mendi` session. Accepts a discovered device, a Bluetooth address (a device UUID on macOS), or automatic selection. Automatic discovery raises `TimeoutError` if no advertisement matches. A device without the V4 service raises `ValueError`. |

The connection timeout configures discovery and is passed to Bleak. Use `asyncio.timeout()` around the operation when you need an overall deadline.

## Mendi session

The session is implemented by [`Mendi`](source://src/mendi_link/client.py#Mendi).

| Method | Returns or yields |
| --- | --- |
| `await headband.battery()` | A `Battery` decoded from ABB4. |
| `await headband.frame()` | The current ABB1 snapshot as a protobuf `Frame`. |
| `headband.frames(capacity=128, *, request_optical=False)` | Asynchronous context manager yielding an asynchronous iterator of `Frame`. A nonpositive capacity raises `ValueError`. A second active subscription on the same session raises `RuntimeError`. |

Use one consumer per iterator. The buffer drops the oldest pending frame when full. Disconnection ends iteration. With `request_optical=True`, the client also subscribes to ABB4 and cycles ABB5 notifications. Any ABB1 frame can be yielded, including a frame with motion and temperature alone.

Bleak errors propagate. Invalid protobuf wire data raises `google.protobuf.message.DecodeError`.

## Battery

The [`Battery` dataclass](source://src/mendi_link/client.py#Battery) holds the decoded reading.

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

![Estimated charge stays at zero below 3600 mV, rises linearly to 100 percent at 4100 mV, and then stays there.](assets/workshop/battery-estimate.png)

*At 3850 mV the library reports 50%. The 4112 mV reading above falls on the upper plateau. Workshop Manual, fig. 3, p. 16.* [Battery.percentage implementation](source://src/mendi_link/client.py#Battery.percentage)

## Frame

A generated protobuf message defined in [`mendi_v4.proto`](source://protocol/mendi_v4.proto) with a [Python type declaration](source://src/mendi_link/mendi_v4_pb2.pyi#Frame).

| Fields | Physical meaning | Units and use |
| --- | --- | --- |
| `acc_x`, `acc_y`, `acc_z` | Accelerometer output along three axes. | Raw counts. Inspect changes in headband motion or orientation. |
| `ang_x`, `ang_y`, `ang_z` | Gyroscope output along three axes. | Raw counts. Inspect headband rotation. |
| `temperature_c` | Temperature reported by the headband. | °C. |
| `ir_left`, `ir_right`, `ir_pulse` | Detector response under infrared illumination. | Raw counts. One input wavelength for the estimator. |
| `red_left`, `red_right`, `red_pulse` | Detector response under red illumination. | Raw counts. The second input wavelength for the estimator. |
| `ambient_left`, `ambient_right`, `ambient_pulse` | Background detector response for each channel. | Raw counts. The estimator subtracts it from both wavelength readings in that channel. |

Omitted protobuf fields read as zero. `frame.ListFields()` lists non-default fields. For proto3 scalar fields, zero and omission are indistinguishable.

## Hemoglobin

The conversion uses [`HemoglobinCalibration`](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration) and returns a [`HemoglobinChange`](source://src/mendi_link/hemoglobin.py#HemoglobinChange).

| API | Meaning |
| --- | --- |
| `HemoglobinCalibration(*, ir_hbo, ir_hbr, red_hbo, red_hbr, ir_path_cm, red_path_cm)` | Four decadic molar extinction coefficients in M⁻¹ cm⁻¹ and two effective optical path lengths in cm. Coefficients must be finite and nonnegative and allow the two hemoglobin species to be distinguished. Path lengths must be finite and positive. |
| `calibration.estimate(frame, *, baseline, channel="left")` | Returns a `HemoglobinChange` for `left`, `right`, or `pulse`. An invalid channel or unusable optical readings raise `ValueError`. |
| `HemoglobinChange.delta_hbo_um`, `HemoglobinChange.delta_hbr_um` | Estimated concentration changes in µmol/L relative to `baseline`. |

| Input | Role in the calculation |
| --- | --- |
| `frame` | Current optical measurement. |
| `baseline` | Reference optical measurement defining zero change. |
| `channel` | Selects matching IR, red, and ambient readings from `left`, `right`, or `pulse`. Use calibration values for that channel. |
| `ir_hbo`, `ir_hbr`, `red_hbo`, `red_hbr` | Describe how strongly each hemoglobin species absorbs each wavelength. Both wavelengths contribute to both estimates. |
| `ir_path_cm`, `red_path_cm` | Effective distances that light travels through tissue, accounting for scattering. |
