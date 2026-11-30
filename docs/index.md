---
title: mendi-link
description: Documentation for the asynchronous Mendi V4 Python client.
sidebar_position: 1
---

# mendi-link

mendi-link is an unofficial asynchronous Python client for Mendi V4 headbands. It reads battery status and sensor snapshots, receives raw optical frames, and estimates changes in oxygenated and deoxygenated hemoglobin when supplied with calibration data.

| Start here | What you'll do |
| --- | --- |
| Tutorials | [Read your first snapshot](quickstart.md) or [calculate HbO and HbR changes offline](tutorials/hemoglobin.md). |
| How-to guides | [Capture optical frames](optical-data.md), [print HbO and HbR in the terminal](how-to/hemoglobin-cli.md), or [troubleshoot missing connections and frames](how-to/troubleshoot.md). |
| Reference | Look up signatures, types, units, and errors in the [Python API](api.md). |
| Explanation | See [how BLE notifications become optical frames and hemoglobin estimates](explanation/measurements.md). |

mendi-link is MIT licensed. The [Rust mendi crate](https://docs.rs/crate/mendi/0.0.2) provided the V4 protocol definitions and battery estimate. [mendi-ble-python](https://github.com/BioMycoBit/mendi-ble-python) informed device discovery.
