---
title: Discover and select devices
description: Scan for Mendi headbands, filter multiple peripherals, connect by address or UUID, and reconnect automatically.
sidebar_position: 4
---

# Discover and select devices

When working in an environment with multiple Bluetooth peripherals—or when reconnecting repeatedly to the same headband—you often want explicit control over discovery, device selection, timeouts, and reconnection.

---

## Scan and list all nearby headbands

[`discover()`](../api.md#mendi_link.client.discover) scans for BLE advertisements for `timeout` seconds and returns every peripheral that either:

1. Advertises the Mendi V4 GATT service UUID (`fc3eabb0-c6c4-49e6-922a-6e551c455af5`), or
2. Broadcasts a local/device name beginning with `"Mendi"` (case-insensitive).

```python
import asyncio
from mendi_link import discover


async def list_headbands() -> None:
    devices = await discover(timeout=10.0)
    if not devices:
        print("No Mendi headbands found.")
        return

    for index, dev in enumerate(devices, start=1):
        print(f"[{index}] name={dev.name!r} address={dev.address}")


asyncio.run(list_headbands())
```

Unlike `connect()`, `discover()` **never raises `TimeoutError`** when nothing is found—it simply returns an empty list `[]`.

---

## Connect to a specific headband

Pass either a `BLEDevice` returned by `discover()` or a platform identifier string directly to [`connect(device=...)`](../api.md#mendi_link.client.connect):

=== "Select from `discover()`"

    Passing a `BLEDevice` skips a second scan and connects straight to that peripheral:

    ```python
    import asyncio
    from mendi_link import connect, discover


    async def connect_selected(target_suffix: str) -> None:
        devices = await discover(timeout=8.0)
        selected = next(
            (d for d in devices if d.address.upper().endswith(target_suffix.upper())),
            None,
        )
        if selected is None:
            raise LookupError(f"No headband ending in {target_suffix}")

        async with connect(selected, timeout=10.0) as headband:
            battery = await headband.battery()
            print(f"Connected to {selected.address}: {battery.percentage}%")


    # Example usage: asyncio.run(connect_selected("4A:1F"))
    ```

=== "Windows & Linux (MAC address)"

    On Windows and Linux, pass the 48-bit Bluetooth MAC address string:

    ```python
    import asyncio
    from mendi_link import connect


    async def connect_by_mac() -> None:
        async with connect("E4:65:B8:12:34:56", timeout=10.0) as headband:
            battery = await headband.battery()
            print(f"{battery.voltage_mv} mV")
    ```

=== "macOS (CoreBluetooth UUID)"

    macOS hides hardware MAC addresses from applications and assigns each peripheral a stable per-host UUID. Run `discover()` once to print `dev.address`, then pass that UUID string:

    ```python
    import asyncio
    from mendi_link import connect


    async def connect_by_uuid() -> None:
        device_uuid = "6F8A2B10-4D3E-4C1A-9E22-81A0C3D5E7F9"
        async with connect(device_uuid, timeout=10.0) as headband:
            battery = await headband.battery()
            print(f"{battery.voltage_mv} mV")
    ```

---

## Understand timeout layering

When `connect(device=None, timeout=10.0)` performs automatic discovery, `timeout` is applied **twice** in sequence:

1. Up to `timeout` seconds waiting for `BleakScanner.find_device_by_filter(...)` to spot a matching advertisement.
2. Up to `timeout` seconds inside `BleakClient(..., timeout=timeout)` establishing the GATT link and discovering services.

```mermaid
flowchart LR
    START(["connect(timeout=10)"]) --> SCAN["BLE Scan<br/>(up to 10 s)"]
    SCAN -- "found" --> GATT["GATT Connect & Services<br/>(up to 10 s)"]
    SCAN -- "none" --> ERR1["TimeoutError"]
    GATT -- "has fc3eabb0" --> YIELD(["Yield Mendi session"])
    GATT -- "missing fc3eabb0" --> ERR2["ValueError"]
```

!!! tip "Use `asyncio.timeout()` for strict wall-clock budgets"
    Wrap `async with connect(...)` inside `async with asyncio.timeout(total_seconds):` whenever your UI or CLI needs a single hard deadline covering discovery, connection, and initial characteristic reads.

---

## Reconnect automatically with exponential backoff

BLE links can drop if the wearer walks out of range or powers the headband off and back on. Always exit both `headband.frames()` and `connect()` before opening a fresh connection:

```python
import asyncio
from bleak.exc import BleakError
from mendi_link import connect


async def resilient_monitor(max_attempts: int = 5) -> None:
    backoff_s = 1.0
    for attempt in range(1, max_attempts + 1):
        try:
            async with connect(timeout=8.0) as headband:
                backoff_s = 1.0  # Reset backoff once connected
                battery = await headband.battery()
                print(f"[Attempt {attempt}] Connected ({battery.percentage}%)")

                async with headband.frames(request_optical=True) as stream:
                    async for frame in stream:
                        print(f"IR_L={frame.ir_left} Temp={frame.temperature_c:.1f}°C")
                print("Headband disconnected; retrying...")
        except (TimeoutError, BleakError, OSError) as err:
            print(f"[Attempt {attempt}/{max_attempts}] BLE error: {err}")

        if attempt < max_attempts:
            await asyncio.sleep(backoff_s)
            backoff_s = min(backoff_s * 2.0, 15.0)
```
