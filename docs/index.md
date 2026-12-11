---
title: Mendi V4 developer guide
description: Asynchronous Python client and fNIRS toolkit for Mendi V4 headbands over Bluetooth LE.
sidebar_position: 1
---

# Mendi V4 developer guide

**`mendi-link`** is an unofficial, fully typed asynchronous Python 3.11+ client for **Mendi V4** functional near-infrared spectroscopy (fNIRS) headbands over Bluetooth Low Energy (BLE).

Built on [Bleak](https://bleak.readthedocs.io/) and Protocol Buffers, it gives researchers, toolmakers, and biofeedback developers clean programmatic access to raw multi-channel optical counts, 6-axis motion telemetry, onboard temperature, battery diagnostics, and baseline-relative hemoglobin concentration changes ($\Delta\text{HbO}_2$ and $\Delta\text{HbR}$).

!!! warning "Unofficial research & developer library"
    `mendi-link` is an independent open-source library and is not affiliated with or endorsed by Mendi Innovations AB. Hemoglobin estimates have been verified mathematically against forward synthetic models and are intended for research and prototyping—not medical diagnosis.

---

## System overview

```mermaid
flowchart LR
    subgraph HW["Mendi V4 Headband"]
        OPT["Optical Frontend<br/>IR · Red · Ambient<br/>(left, right, pulse)"]
        IMU["6-Axis IMU & Temp<br/>acc_x/y/z · ang_x/y/z · °C"]
        PWR["Battery ADC<br/>mV · charging · USB"]
    end

    subgraph BLE["BLE GATT (fc3eabb0-…)"]
        ABB1["ABB1 · Frame<br/>Read / Notify"]
        ABB4["ABB4 · Adc<br/>Read / Notify"]
        ABB2["ABB2 · Start / stop"]
        ABB6["ABB6 · Calibration notifications"]
    end

    subgraph LIB["mendi-link (Python asyncio)"]
        SES["connect() → Mendi<br/>Bounded Queue (cap=128)"]
        DEC["Typed Models<br/>Frame · TimedFrame · Battery"]
        MBLL["HemoglobinCalibration<br/>Modified Beer–Lambert"]
    end

    OPT & IMU --> ABB1
    PWR --> ABB4
    ABB2 -. "controls sampling" .-> OPT
    ABB6 --> SES
    ABB1 & ABB4 <--> SES
    SES -. "request_optical=True" .-> ABB2
    SES --> DEC --> MBLL
```

---

## Choose where to start

Pick the guide that matches the hardware and calibration data you have right now:

| What you have | Recommended guide | What you will accomplish |
| --- | --- | --- |
| **Python 3.11+ only** (no headband required) | [Run an offline measurement](tutorials/hemoglobin.md) | Construct synthetic `Frame` messages and verify $\Delta\text{HbO}_2$ / $\Delta\text{HbR}$ math by hand. |
| **Mendi V4 headband + BLE adapter** | [Read your first headband](quickstart.md) | Install `mendi-link`, connect over BLE, and read battery state and sensor temperature. |
| **Multiple headbands or known MAC/UUID** | [Discover and select devices](how-to/device-selection.md) | Scan with `discover()`, filter peripherals, connect directly by address, and auto-reconnect. |
| **Working BLE connection** | [Capture optical samples](optical-data.md) | Stream live `ABB1` notifications using active (`request_optical=True`) or passive capture. |
| **Detector calibration coefficients** | [Record changes as CSV](how-to/hemoglobin-cli.md) | Configure `calibration.toml` and stream signed $\mu\text{mol/L}$ changes to CSV from the CLI. |
| **Custom Python application** | [Build a real-time pipeline](how-to/custom-pipeline.md) | Average multi-frame baselines, gate motion artifacts with the IMU, and record raw protobufs. |

---

## Quick glimpse

Every network and subscription lifetime in `mendi-link` is managed with standard `async with` context managers—ensuring GATT notifications and BLE connections are always released cleanly on exit, timeout, or exception:

```python
import asyncio
from mendi_link import connect


async def main() -> None:
    async with asyncio.timeout(25):
        async with connect() as headband:
            battery = await headband.battery()
            print(f"Battery: {battery.voltage_mv} mV (~{battery.percentage}%)")

            async with headband.frames(request_optical=True) as stream:
                frame = await anext(stream)
                print(
                    f"Left optical: IR={frame.ir_left}, "
                    f"Red={frame.red_left}, Ambient={frame.ambient_left}"
                )


asyncio.run(main())
```

---

## Documentation map

This documentation is organized around four distinct developer needs:

- **Tutorials** — Hands-on lessons that take you through your first BLE read ([Read your first headband](quickstart.md)) and your first concentration calculation ([Run an offline measurement](tutorials/hemoglobin.md)).
- **How-to guides** — Focused recipes for [device discovery](how-to/device-selection.md), [optical streaming](optical-data.md), [CSV recording](how-to/hemoglobin-cli.md), [real-time signal pipelines](how-to/custom-pipeline.md), and [troubleshooting](how-to/troubleshoot.md).
- **Reference** — Complete signatures, exceptions, and units in the [Python API](api.md), plus GATT UUIDs and wire field definitions in the [BLE & Protobuf protocol reference](reference/protocol.md).
- **Explanation** — Deeper background on [how a measurement is formed](explanation/measurements.md) (continuous capture and host timing and Modified Beer–Lambert physics) and an [architecture & codebase tour](explanation/codebase.md).
