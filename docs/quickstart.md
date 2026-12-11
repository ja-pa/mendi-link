---
title: Read your first headband
description: Install mendi-link, verify Bluetooth LE access, and read battery and temperature from a Mendi V4 headband.
sidebar_position: 2
---

# Read your first headband

In this tutorial you will install `mendi-link`, connect to a Mendi V4 headband over Bluetooth Low Energy, read its battery voltage and sensor temperature, and verify clean disconnection.

## Before you begin

Make sure you have:

1. **Python 3.11 or later** (`python --version`).
2. **A Bluetooth LE 4.0+ adapter** enabled on your computer.
3. **A charged, powered-on Mendi V4 headband** within 1–2 metres of the computer.
4. **No competing BLE connection** — force-close the official Mendi mobile app on nearby phones or tablets. A Mendi headband stops advertising once another central holds a connection to it.

=== "Windows"

    Windows 10 and 11 work out of the box via the built-in WinRT Bluetooth stack (`bleak` installs the required `winrt-*` packages automatically). Do **not** manually pair the headband in Windows Settings; let `mendi-link` connect directly to its BLE advertisement.

=== "macOS"

    Grant **Bluetooth** permission to your terminal app or IDE under **System Settings → Privacy & Security → Bluetooth** when prompted. Note that macOS CoreBluetooth identifies BLE peripherals by a system-assigned UUID string rather than a hardware MAC address.

=== "Linux"

    Ensure the BlueZ daemon (`bluetoothd`) is running (`systemctl status bluetooth`) and your user has permission to scan BLE advertisements (typically via the `bluetooth` group or D-Bus policy).

---

## Step 1: Install `mendi-link`

Install either from a prebuilt GitHub Release wheel or directly from a local source checkout:

=== "From source checkout (pip)"

    ```sh
    python -m pip install .
    ```

=== "From source checkout (uv)"

    ```sh
    uv sync
    ```

=== "From GitHub Release wheel"

    Download the `.whl` archive from [GitHub Releases](https://github.com/ja-pa/mendi-link/releases) (for example `mendi_link-0.1.6-py3-none-any.whl`) and install it:

    ```sh
    python -m pip install mendi_link-0.1.6-py3-none-any.whl
    ```

---

## Step 2: Read battery status and a sensor snapshot

Create a file named `read_headband.py` with the following script:

```python
import asyncio
from mendi_link import connect


async def main() -> None:
    # Bound discovery, GATT connection, and both characteristic reads to 25s
    async with asyncio.timeout(25):
        async with connect() as headband:
            power = await headband.battery()
            print(
                f"Battery: {power.voltage_mv} mV (~{power.percentage}%) | "
                f"charging={power.charging}, usb={power.usb_connected}"
            )

            frame = await headband.frame()
            print(
                f"Temperature: {frame.temperature_c:.2f} °C | "
                f"Accel XYZ: ({frame.acc_x}, {frame.acc_y}, {frame.acc_z})"
            )


asyncio.run(main())
```

### What this code does

1. **`asyncio.timeout(25)`** sets an overall wall-clock deadline covering BLE scanning, GATT service discovery, and both read operations.
2. **`async with connect() as headband:`** scans for the first peripheral advertising the Mendi V4 service UUID (`fc3eabb0-c6c4-49e6-922a-6e551c455af5`) or a name starting with `"Mendi"`, verifies the V4 GATT service is present, and yields a [`Mendi`](api.md#mendi_link.client.Mendi) session.
3. **`await headband.battery()`** reads GATT characteristic `ABB4` and decodes it into an immutable [`Battery`](api.md#mendi_link.client.Battery) dataclass.
4. **`await headband.frame()`** reads GATT characteristic `ABB1` and decodes a Protocol Buffers [`Frame`](api.md#frame-protobuf-message) snapshot.

---

## Step 3: Run the script and verify output

Power on your headband and run the script:

```sh
python read_headband.py
```

A successful run prints two telemetry lines and returns cleanly to your shell prompt:

```text
Battery: 3925 mV (~65%) | charging=False, usb=False
Temperature: 25.75 °C | Accel XYZ: (-2793, 14474, 325)
```

Returning cleanly to the prompt confirms that `connect()` disconnected the BLE link on context exit.

!!! info "Why are optical counts zero in `headband.frame()`?"
    If you print `frame.ir_left` or `frame.red_left` from a one-shot `headband.frame()` snapshot while the sensor is idle, they will often be `0`. In Protocol Buffers v3, omitted scalar fields decode to zero, and an idle V4 headband frequently populates only motion (`acc_*`, `ang_*`) and `temperature_c` on `ABB1` until optical sampling is active.

---

## If something goes wrong

- **`TimeoutError` after 10 or 25 seconds:** The scan saw no matching advertisement. Confirm the headband LED is pulsing, move it closer, and ensure your phone's Bluetooth or Mendi app is closed. See [Troubleshoot a capture](how-to/troubleshoot.md#the-scan-finds-no-headband).
- **`ValueError: The connected device does not expose the Mendi V4 service`:** Another device matched by name prefix or address, or the hardware uses an older non-V4 firmware revision.

## Next steps

- Stream live infrared, red, and ambient counts in [Capture optical samples](optical-data.md).
- Practice converting counts into hemoglobin changes without hardware in [Run an offline measurement](tutorials/hemoglobin.md).
