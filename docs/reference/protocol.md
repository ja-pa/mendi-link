---
title: BLE & Protobuf protocol reference
description: GATT service UUIDs, characteristic behaviors, battery curve, and Protocol Buffers wire specification for Mendi V4.
sidebar_position: 10
---

# BLE & Protobuf protocol reference

This page documents the Bluetooth Low Energy (BLE) GATT profile and Protocol Buffers v3 wire messages spoken by **Mendi V4** headbands and implemented in [`src/mendi_link/client.py`](source://src/mendi_link/client.py) and [`protocol/mendi_v4.proto`](source://protocol/mendi_v4.proto).

![Mendi V4 BLE GATT Service and Protocol Buffers Wire Schema](../assets/diagrams/frame-wire-layout.svg)

---

## 1. BLE advertisement matching

During [`discover()`](../api.md#mendi_link.client.discover) and automatic [`connect(device=None)`](../api.md#mendi_link.client.connect), `mendi-link` evaluates [`_matches(device, adv)`](source://src/mendi_link/client.py#_matches):

- **Service UUID match:** `"fc3eabb0-c6c4-49e6-922a-6e551c455af5" in adv.service_uuids`, **OR**
- **Name prefix match:** `(adv.local_name or device.name or "").casefold().startswith("mendi")`.

After establishing a GATT connection, `connect()` strictly requires the primary service `fc3eabb0-c6c4-49e6-922a-6e551c455af5` to be present in `client.services`; otherwise it disconnects immediately and raises `ValueError`.

---

## 2. GATT service & characteristic table

All characteristics reside under the vendor-specific 128-bit base UUID `fc3eXXXX-c6c4-49e6-922a-6e551c455af5`:

| Short ID | Full 128-bit UUID | GATT Ops | Wire Payload | Behavior in `mendi-link` |
| --- | --- | --- | --- | --- |
| **`ABB0`** | `fc3eabb0-c6c4-49e6-922a-6e551c455af5` | Primary Service | — | Verified during `connect()`. |
| **`ABB1`** | `fc3eabb1-c6c4-49e6-922a-6e551c455af5` | Read, Notify | `mendi_link.v4.Frame` | Read once by `headband.frame()`; subscribed by `frames()` and `timed_frames()`. |
| **`ABB2`** | `fc3eabb2-c6c4-49e6-922a-6e551c455af5` | Write with response | Sensor command | Start and stop continuous sampling. |
| **`ABB4`** | `fc3eabb4-c6c4-49e6-922a-6e551c455af5` | Read, Notify | `mendi_link.v4.Adc` | Read by `headband.battery()`; also kept subscribed during `frames(request_optical=True)`. |
| **`ABB5`** | `fc3eabb5-c6c4-49e6-922a-6e551c455af5` | Notify | Diagnostics | Used only by the comparison tool [probe_optical.py](source://scripts/probe_optical.py). |
| **`ABB6`** | `fc3eabb6-c6c4-49e6-922a-6e551c455af5` | Notify | Calibration | Subscribe before `ABB4` for active capture. Notification contents are ignored. |

---

## 3. Protocol Buffers wire schema (`mendi_v4.proto`)

```protobuf
syntax = "proto3";
package mendi_link.v4;

message Frame {
  int32 acc_x = 1;
  int32 acc_y = 2;
  int32 acc_z = 3;
  int32 ang_x = 4;
  int32 ang_y = 5;
  int32 ang_z = 6;
  float temperature_c = 7;
  int32 ir_left = 8;
  int32 red_left = 9;
  int32 ambient_left = 10;
  int32 ir_right = 11;
  int32 red_right = 12;
  int32 ambient_right = 13;
  int32 ir_pulse = 14;
  int32 red_pulse = 15;
  int32 ambient_pulse = 16;
}

message Adc {
  uint32 voltage_mv = 1;
  bool charging = 2;
  bool usb_connected = 3;
}
```

### Wire-level encoding details

- **Proto3 default-zero omission:** Any scalar field equal to `0` (`false` for `bool`, `0.0` for `float`) is omitted on the wire. An empty payload `b""` is valid in proto3 for `Frame` (decoding to all zeros), whereas `Battery.decode(b"")` raises `ValueError` because `voltage_mv == 0` indicates an absent battery reading.
- **Standard `int32` varints (not `sint32` ZigZag):** Fields `1–6` and `8–16` use standard protobuf `int32` wire type `0` (varint). Negative accelerometer or gyroscope counts are therefore sign-extended to 10-byte varints on the wire.
- **IEEE-754 32-bit `float` (`temperature_c`):** Field `7` uses wire type `5` (tag byte `0x3d` = `(7 << 3) | 5`) followed by 4 little-endian IEEE-754 float bytes.

### Verified hardware wire captures

These byte sequences from [`tests/test_client.py`](source://tests/test_client.py) were captured from real Mendi V4 hardware:

| Characteristic | Hex payload | Decoded fields |
| --- | --- | --- |
| `ABB4` (`Adc`) | `08 b9 1c` | `voltage_mv=3641`, `charging=False`, `usb_connected=False` (`percentage == 8%`) |
| `ABB4` (`Adc`) | `08 90 20 10 01 18 01` | `voltage_mv=4112`, `charging=True`, `usb_connected=True` (`percentage == 100%`) |
| `ABB1` (idle `Frame`) | `0897eaffffffffffffff01108a7118c50220ca0f28adf6ffffffffffffff0130bdf3ffffffffffffff013d0000b741` | `acc_x=-2793`, `acc_y=14474`, `acc_z=325`, `ang_x=2026`, `ang_y=-1195`, `ang_z=-1571`, `temperature_c=22.875`, all optical counts `0` |

---

## 4. Battery percentage curve (`ABB4`)

![Battery voltage to percentage curve](../assets/diagrams/battery-curve.svg)

`Battery.percentage` converts `voltage_mv` using the same linear 3600–4100 mV heuristic established by the [`mendi` Rust crate](https://docs.rs/crate/mendi/0.0.2):

$$\text{percentage} = \min\!\left(100,\; \max\!\left(0,\; \left\lfloor \frac{\texttt{voltage\_mv} - 3600 + 2}{5} \right\rfloor \right)\right)$$

| `voltage_mv` | Calculation | `percentage` |
| --- | --- | --- |
| `0` | Rejected by `Battery.decode()` | Raises `ValueError` |
| `<= 3602` | Clamped at lower bound / floor | `0%` |
| `3603` | `(3 + 2) // 5` | `1%` |
| `3641` | `(41 + 2) // 5` | `8%` |
| `3850` | `(250 + 2) // 5` | `50%` |
| `>= 4098` | `(498 + 2) // 5` → clamped at `100` | `100%` |

---

## 5. Continuous optical capture

Both streaming methods default to passive `ABB1` notifications. With `request_optical=True` the client follows the Android training sequence observed on V4 firmware 1.0.1.

1. On Windows, request a throughput-optimized connection when available.
2. Subscribe to `ABB6` and then `ABB4`. Ignore their notification payloads.
3. Write `10 1e 1d 00 01 00 00` to `ABB2` with response, then subscribe to `ABB1`.
4. On exit while connected, write `10 1e` to `ABB2` with response and unsubscribe from `ABB1`, `ABB4` and `ABB6` in that order. Release the Windows preference if acquired.

The sensor writes encode address `0x1e` in field 2. Start carries fixed32 field 3 with value `0x100`. Stop omits the zero-valued field. No command is sent per sample.

| Setting | Default | Meaning |
| --- | --- | --- |
| `connect(timeout=...)` | 10 s | Discovery and connection timeout. |
| `capacity` | 128 | Pending frames per subscription. Overflow evicts the oldest item. |
| `request_pause` | 2.0 | Compatibility argument only. Must be positive and finite. |
| Queue wait timeout | 1 s | Recheck connection state when idle. Use `asyncio.timeout` for an application deadline. |

`TimedFrame` adds [host receipt metadata](../optical-data.md#measure-delivery-and-queue-losses) in Python. Serializing the protobuf `Frame` alone omits these fields.
