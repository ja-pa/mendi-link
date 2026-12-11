---
title: Python API reference
description: Complete public API signatures, dataclasses, Frame fields, units, and exception contracts for mendi_link.
sidebar_position: 9
---

# Python API reference

All public symbols are exported directly from the top-level `mendi_link` package (`src/mendi_link/py.typed` ships PEP 561 inline type annotations and `.pyi` stubs for `mypy` and `pyright`):

```python
from mendi_link import (
    Battery,
    Frame,
    HemoglobinCalibration,
    HemoglobinChange,
    Mendi,
    TimedFrame,
    connect,
    discover,
)
```

---

## Public surface at a glance

| Symbol | Kind | Summary |
| --- | --- | --- |
| [`discover`](#mendi_link.client.discover) | `async def` | Scan BLE advertisements for Mendi V4 peripherals and return matching `BLEDevice` objects. |
| [`connect`](#mendi_link.client.connect) | `@asynccontextmanager` | Connect to a headband (or first discovered match), verify the V4 GATT service, and yield [`Mendi`](#mendi_link.client.Mendi). |
| [`Mendi`](#mendi_link.client.Mendi) | `class` | Active session providing `battery()`, `frame()`, `frames()` and `timed_frames()`. |
| [`TimedFrame`](#mendi_link.client.TimedFrame) | Frozen dataclass | Sensor frame, host receipt time, sequence number and cumulative queue losses. |
| [`Battery`](#mendi_link.client.Battery) | `@dataclass(frozen=True)` | Decoded `ABB4` battery voltage (`voltage_mv`), status flags, and linear `percentage` property. |
| [`Frame`](#frame-protobuf-message) | `google.protobuf.message.Message` | Decoded `ABB1` sensor payload with 6-axis IMU, `temperature_c`, and 3-channel optical counts. |
| [`HemoglobinCalibration`](#mendi_link.hemoglobin.HemoglobinCalibration) | `@dataclass(frozen=True, kw_only=True)` | Validated extinction coefficients and effective path lengths with `.estimate(...)`. |
| [`HemoglobinChange`](#mendi_link.hemoglobin.HemoglobinChange) | `@dataclass(frozen=True)` | Baseline-relative `delta_hbo_um` and `delta_hbr_um` in $\mu\text{mol/L}$ ($\mu\text{M}$). |

---

## Discovery & session management

::: mendi_link.client.discover

---

::: mendi_link.client.connect

---

::: mendi_link.client.Mendi

---

## Timed notifications

::: mendi_link.client.TimedFrame

See [Measure delivery and queue losses](optical-data.md#measure-delivery-and-queue-losses) for the clock and counter semantics.

## Battery telemetry { #battery }

::: mendi_link.client.Battery

---

## `Frame` (Protobuf message)

`mendi_link.Frame` is generated from [`protocol/mendi_v4.proto`](source://protocol/mendi_v4.proto) (type stubs in [`src/mendi_link/mendi_v4_pb2.pyi`](source://src/mendi_link/mendi_v4_pb2.pyi)). All 16 fields are keyword-constructible in Python (`Frame(ir_left=1200, red_left=1100, ambient_left=100)`) and default to `0` (or `0.0` for `temperature_c`) when omitted on the wire.

| Field # | Attribute | Python type | Proto3 type | Units & description |
| --- | --- | --- | --- | --- |
| `1` | `acc_x` | `int` | `int32` | Signed linear accelerometer X-axis raw count. |
| `2` | `acc_y` | `int` | `int32` | Signed linear accelerometer Y-axis raw count. |
| `3` | `acc_z` | `int` | `int32` | Signed linear accelerometer Z-axis raw count. |
| `4` | `ang_x` | `int` | `int32` | Signed angular motion (gyroscope) X-axis raw count. |
| `5` | `ang_y` | `int` | `int32` | Signed angular motion (gyroscope) Y-axis raw count. |
| `6` | `ang_z` | `int` | `int32` | Signed angular motion (gyroscope) Z-axis raw count. |
| `7` | `temperature_c` | `float` | `float` | Onboard sensor temperature in degrees Celsius (°C). |
| `8` | `ir_left` | `int` | `int32` | Left prefrontal infrared photodiode raw count. |
| `9` | `red_left` | `int` | `int32` | Left prefrontal red photodiode raw count. |
| `10` | `ambient_left` | `int` | `int32` | Left prefrontal dark ambient raw count. |
| `11` | `ir_right` | `int` | `int32` | Right prefrontal infrared photodiode raw count. |
| `12` | `red_right` | `int` | `int32` | Right prefrontal red photodiode raw count. |
| `13` | `ambient_right` | `int` | `int32` | Right prefrontal dark ambient raw count. |
| `14` | `ir_pulse` | `int` | `int32` | Auxiliary pulse channel infrared photodiode raw count. |
| `15` | `red_pulse` | `int` | `int32` | Auxiliary pulse channel red photodiode raw count. |
| `16` | `ambient_pulse` | `int` | `int32` | Auxiliary pulse channel dark ambient raw count. |

### Useful `Frame` methods

- **`Frame.FromString(data: bytes) -> Frame`** — Parse raw wire bytes read from `ABB1`. Raises `google.protobuf.message.DecodeError` on truncated or malformed protobuf data.
- **`frame.SerializeToString() -> bytes`** — Serialize the frame back to compact binary protobuf wire format.
- **`pickle.dumps(frame)` / `pickle.loads(...)`** — Supported out of the box for multiprocessing queues and offline caches.

---

## Hemoglobin estimation { #hemoglobin }

::: mendi_link.hemoglobin.HemoglobinCalibration

---

::: mendi_link.hemoglobin.HemoglobinChange

---

## GATT UUID constants

`mendi_link.client` also defines the following 128-bit GATT UUID strings used on the wire (see [BLE & Protobuf protocol reference](reference/protocol.md) for wire behavior):

| Constant | UUID string | Role |
| --- | --- | --- |
| `mendi_link.client.SERVICE` | `fc3eabb0-c6c4-49e6-922a-6e551c455af5` | Mendi V4 primary BLE GATT service. |
| `mendi_link.client.FRAME` | `fc3eabb1-c6c4-49e6-922a-6e551c455af5` | `ABB1` sensor `Frame` characteristic. |
| `mendi_link.client.SENSOR` | `fc3eabb2-c6c4-49e6-922a-6e551c455af5` | `ABB2` optical start and stop commands. |
| `mendi_link.client.ADC` | `fc3eabb4-c6c4-49e6-922a-6e551c455af5` | `ABB4` battery `Adc` characteristic. |
| `mendi_link.client.DIAGNOSTICS` | `fc3eabb5-c6c4-49e6-922a-6e551c455af5` | `ABB5` diagnostics for comparison tests. |
| `mendi_link.client.CALIBRATION` | `fc3eabb6-c6c4-49e6-922a-6e551c455af5` | `ABB6` calibration notifications during active sampling. |

---

## Exception reference

| Exception | Raised by | Condition |
| --- | --- | --- |
| `TimeoutError` | `connect(device=None)`, `asyncio.timeout(...)` | No matching BLE advertisement found within `timeout`, GATT handshake timed out, or caller deadline expired. |
| `ValueError` | `connect()`, `Battery.decode()`, `Mendi.battery()`, `Mendi.frames()`, `Mendi.timed_frames()`, `HemoglobinCalibration`, `estimate()` | Missing V4 GATT service; zero/absent battery voltage; invalid `capacity` or `request_pause`; invalid calibration matrix; non-positive ambient-corrected optical counts. |
| `RuntimeError` | `Mendi.frames()`, `Mendi.timed_frames()` | Opening a second subscription of either kind on the same `Mendi` session. |
| `bleak.exc.BleakError` | `discover()`, `connect()`, `battery()`, `frame()`, `frames()`, `timed_frames()` | Adapter powered off, missing OS Bluetooth permissions, GATT read, write or notification rejection, or unexpected transport error. |
| `google.protobuf.message.DecodeError` | `Battery.decode()`, `battery()`, `frame()`, `frames()`, `timed_frames()` | Corrupted or truncated Protocol Buffers payload received on `ABB1` or `ABB4`. |
