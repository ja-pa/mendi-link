---
title: Troubleshoot a capture
description: Diagnose BLE discovery failures, missing optical counts, disconnects, and Beer-Lambert validation errors.
sidebar_position: 8
---

# Troubleshoot a capture

Use the diagnostic flowchart below to pinpoint where a BLE session or optical calculation is failing, then jump to the matching resolution section.

```mermaid
flowchart TD
    START(["Issue during capture"]) --> STAGE{"Where does it fail?"}

    STAGE -- "discover() is [] or<br/>connect() TimeoutError" --> S1["1. Scan & Advertisement<br/>• Close mobile Mendi app<br/>• Power cycle headband<br/>• Check OS BLE permissions"]
    STAGE -- "connect() raises<br/>ValueError" --> S2["2. Wrong GATT Peripheral<br/>• Missing fc3eabb0 service<br/>• Filter discover() results"]
    STAGE -- "ir_* and red_*<br/>are 0" --> S3["3. Idle Optical Frontend<br/>• Use frames(request_optical=True)<br/>• Avoid one-shot frame() for fNIRS"]
    STAGE -- "estimate() raises<br/>ValueError" --> S4["4. Signal / Calibration Check<br/>• ir - amb <= 0 or red - amb <= 0<br/>• Check forehead contact & hair<br/>• Check 6 calibration values"]
    STAGE -- "Stream stops or<br/>RuntimeError" --> S5["5. Lifecycle & Timeouts<br/>• Wrap in asyncio.timeout()<br/>• Single frames() per session"]
```

---

## 1. The scan finds no headband (`[]` or `TimeoutError`) { #the-scan-finds-no-headband }

If `connect()` raises `TimeoutError: No Mendi advertisement found within the scan timeout`, run this minimal scanner to inspect every matching peripheral visible to Bleak:

```python
import asyncio
from mendi_link import discover


async def main() -> None:
    devices = await discover(timeout=15.0)
    print(f"Found {len(devices)} matching device(s)")
    for device in devices:
        print(f"  name={device.name!r}  address={device.address}")


asyncio.run(main())
```

If `Found 0 matching device(s)` is printed, check each item in order:

1. **Close the Mendi phone/tablet app (or toggle phone Bluetooth off):** BLE peripherals stop broadcasting connectable advertisements while a central already holds an active connection.
2. **Verify headband power:** Press the headband button and confirm its status LED pulses rather than staying dark or solid off.
3. **Avoid manual OS pairing on Windows:** Do **not** pair the headband in Windows *Bluetooth & devices* settings beforehand; Windows can hold an idle GATT link that hides advertisements from scanners. Remove the device from Windows Bluetooth settings if previously paired.
4. **Check OS permissions:**
    - **macOS:** Confirm your terminal or IDE is enabled under **System Settings → Privacy & Security → Bluetooth**.
    - **Linux:** Confirm `bluetoothd` is active (`systemctl is-active bluetooth`) and test whether `bluetoothctl scan le` sees advertisements.

---

## 2. `ValueError: The connected device does not expose the Mendi V4 service`

`connect()` verifies that GATT service `fc3eabb0-c6c4-49e6-922a-6e551c455af5` exists before yielding a `Mendi` session. This error occurs when:

- You passed an explicit Bluetooth MAC/UUID belonging to a different BLE device.
- Another nearby BLE device has a name starting with `"Mendi"` (such as an older non-V4 hardware revision or custom peripheral) that does not implement the V4 GATT table. Use [`discover()`](device-selection.md) to list all candidates and select your V4 unit explicitly.

---

## 3. The headband connects, `battery()` works, but optical fields are `0`

A working `await headband.battery()` call proves GATT transport is healthy. Zero values in `ir_left`, `red_left`, and `ambient_left` happen for two distinct reasons:

1. **You called one-shot `await headband.frame()` while idle:** An idle headband commonly sends only `acc_*`, `ang_*`, and `temperature_c` on `ABB1`, omitting optical fields (which decode to `0` in proto3).
2. **You called `headband.frames()` without `request_optical=True`:** On Windows and certain firmware states, passive `ABB1` subscriptions do not start the optical measurement cycle. Switch to:

```python
import asyncio
from mendi_link import connect


async def verify_optical() -> None:
    async with asyncio.timeout(20):
        async with connect() as headband:
            async with headband.frames(request_optical=True) as stream:
                for i in range(3):
                    frame = await anext(stream)
                    print(i, frame.ir_left, frame.red_left, frame.ambient_left)
```

---

## 4. `HemoglobinCalibration` or `estimate()` raises `ValueError`

Match the exception message to its root cause:

| Exception message | Cause | Fix |
| --- | --- | --- |
| `The <channel> channel requires positive IR and red readings after ambient subtraction` | Either `ir - ambient <= 0` or `red - ambient <= 0` in `frame` or `baseline`. | Clear hair beneath the sensor pad, seat the headband flush against the forehead, shield from direct sunlight, and skip initial idle frames (`0, 0, 0`). |
| `Extinction coefficients must be finite and nonnegative` | One of `ir_hbo`, `ir_hbr`, `red_hbo`, `red_hbr` is `< 0`, `NaN`, or `inf`. | Check signs and numeric types in `calibration.toml` or Python code. |
| `Effective path lengths must be finite and positive` | `ir_path_cm <= 0` or `red_path_cm <= 0` (or `NaN`/`inf`). | Supply positive effective path lengths in centimetres ($L = d \cdot \text{DPF}$). |
| `Extinction coefficients must separate HbO from HbR` | `ir_hbo * red_hbr == ir_hbr * red_hbo` (singular $2\times 2$ matrix), e.g., all zeros or identical IR/Red rows. | Supply distinct IR and Red wavelength coefficients so the linear system is invertible. |
| `channel must be 'left', 'right', or 'pulse'` | Unrecognized channel name passed to `estimate()`. | Pass `"left"`, `"right"`, or `"pulse"`. |

---

## 5. Streams hang, end early, or raise `RuntimeError`

- **Stream hangs indefinitely without yielding:** A connected peripheral is allowed by BLE GATT to remain silent without disconnecting. Always wrap streaming loops or individual `await anext(stream)` reads inside `asyncio.timeout(...)`.
- **Stream loop exits before reaching your target sample count:** Disconnecting the headband ends async iteration cleanly (`StopAsyncIteration`) rather than raising an exception. Always verify your collected sample count after exiting `async for frame in stream:`.
- **`RuntimeError: A frame subscription is already active`:** `frames()` and `timed_frames()` share one active subscription per connection. Fan out decoded `Frame` objects in Python from a single `async for` loop if multiple consumers need the stream.

## 6. The rate varies or frames go missing

Check `queue_dropped_total` on [timed frames](../optical-data.md#measure-delivery-and-queue-losses). If it rises, disable plotting and disk writes temporarily and compare again. If it stays at zero, compare receipt intervals and changes in optical counts over a longer window. Windows requests a throughput preference when available, but adapter scheduling and radio conditions still affect delivery. Changing `request_pause` has no effect.
