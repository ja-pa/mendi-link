---
title: mendi-link
description: Learn what the Mendi headband measures and how to read its data in Python.
sidebar_position: 1
---

# Welcome to mendi-link

## What is Mendi?

Mendi is a forehead-worn headband designed for neurofeedback. It uses functional near-infrared spectroscopy (fNIRS). The headband emits red and near-infrared light and detects how much light returns from tissue. Oxygenated hemoglobin (HbO) and deoxygenated hemoglobin (HbR) absorb those wavelengths differently. Changes in the detected light can therefore be used to estimate changes in hemoglobin concentration. [How Mendi works](https://help.mendi.io/hc/en-gb/articles/23411724562076-How-Does-Mendi-Work)

![Red and infrared light travel from the headband into tissue and return to a detector.](assets/workshop/optical-measurement.png)

*Optical measurement, schematic. The detector reads returning light at both wavelengths. Adapted from the mendi-link Workshop Manual, fig. 1, p. 4.*

`mendi-link` is an unofficial Python library that connects to Mendi V4 over Bluetooth Low Energy (BLE). It reads battery status, motion and temperature snapshots, and raw optical counts. With calibration coefficients and a baseline frame, it can also estimate changes in HbO and HbR.

## User guide

1. [Install the wheel and read your first snapshot](quickstart.md) to check the connection, battery, and sensor values.
2. [Capture optical frames](optical-data.md) to read IR, red, and ambient counts from the headband.
3. [Print HbO and HbR in the terminal](how-to/hemoglobin-cli.md) when you have calibration values, or [work through the offline tutorial](tutorials/hemoglobin.md) with synthetic data.

If a device is missing or the stream is silent, see [Troubleshoot a connection](how-to/troubleshoot.md).

## Reference and concepts

| If you need to… | Read |
| --- | --- |
| Choose a function for an operation | [Calls at a glance](api.md#calls-at-a-glance) |
| Interpret a field or its units | [Frame](api.md#frame), [Battery](api.md#battery), and [Hemoglobin](api.md#hemoglobin) |
| Understand the optical signal, BLE characteristics, or calibration inputs | [From BLE to HbO and HbR](explanation/measurements.md) |
| Find where a call is implemented or where to make a change | [Codebase guide](explanation/codebase.md) |

mendi-link is MIT licensed. The [Rust mendi crate](https://docs.rs/crate/mendi/0.0.2) provided the V4 protocol definitions and battery estimate. [mendi-ble-python](https://github.com/BioMycoBit/mendi-ble-python) informed device discovery.
