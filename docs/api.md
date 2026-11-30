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
| `async with headband.frames(capacity=128, *, request_optical=False) as frames` | An asynchronous iterator over ABB1 frames. `capacity` must be positive. A second active subscription on the same session raises `RuntimeError`. See [Optical data](optical-data.md) for the request mode. |

Bleak errors propagate. Invalid protobuf wire data raises `google.protobuf.message.DecodeError`.

## Battery

| Member | Meaning |
| --- | --- |
| `voltage_mv` | Voltage in millivolts. |
| `charging`, `usb_connected` | Boolean status flags. |
| `percentage` | Rounded linear estimate from 3600 mV (0%) to 4100 mV (100%), clamped to that range. |
| `Battery.decode(payload)` | Decodes raw ABB4 bytes. An absent or zero voltage raises `ValueError`. |

## Frame

| Fields | Units |
| --- | --- |
| `acc_x`, `acc_y`, `acc_z` | Raw accelerometer counts. |
| `ang_x`, `ang_y`, `ang_z` | Raw gyroscope counts. |
| `temperature_c` | Degrees Celsius as reported by the headband. |
| `ir_left`, `red_left`, `ambient_left` and their `_right` and `_pulse` counterparts | Raw optical counts. |

Omitted protobuf fields read as zero. Use `frame.ListFields()` to inspect populated fields.

## Hemoglobin

| API | Meaning |
| --- | --- |
| `HemoglobinCalibration(ir_hbo=…, ir_hbr=…, red_hbo=…, red_hbr=…, ir_path_cm=…, red_path_cm=…)` | Calibration for a two-wavelength measurement. Coefficients must be finite and nonnegative and allow the two hemoglobin species to be distinguished. Effective path lengths must be finite and positive. |
| `calibration.estimate(frame, *, baseline, channel="left")` | Returns a `HemoglobinChange` for `left`, `right`, or `pulse`. An invalid channel or unusable optical readings raise `ValueError`. |
| `HemoglobinChange.delta_hbo_um`, `HemoglobinChange.delta_hbr_um` | Estimated concentration changes in µmol/L relative to `baseline`. |
