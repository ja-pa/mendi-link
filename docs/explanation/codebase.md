---
title: Codebase guide
description: Find the source behind each public API and follow frames from BLE to the CLI.
sidebar_position: 9
---

# Codebase guide

The public import surface is defined in [`mendi_link/__init__.py`](source://src/mendi_link/__init__.py). From there, the library has two main paths. The BLE client communicates with the headband and decodes protobuf messages. The hemoglobin estimator takes decoded frames and calibration values and runs without Bluetooth, so it can also work with prerecorded frames. The CLI example combines both paths.

## Repository map

| Location | Responsibility | Start reading here |
| --- | --- | --- |
| [`src/mendi_link/client.py`](source://src/mendi_link/client.py) | BLE discovery, connection, battery reads, snapshots, and streaming. | [`connect()`](source://src/mendi_link/client.py#connect) creates the session. [`Mendi.frames()`](source://src/mendi_link/client.py#Mendi.frames) owns the subscriptions and frame buffer. |
| [`protocol/mendi_v4.proto`](source://protocol/mendi_v4.proto) | Wire field names, numbers, and types for `Frame` and battery ADC data. | Read the schema before changing protobuf fields. |
| [`mendi_v4_pb2.py`](source://src/mendi_link/mendi_v4_pb2.py) and [`mendi_v4_pb2.pyi`](source://src/mendi_link/mendi_v4_pb2.pyi) | Generated runtime bindings and Python type declarations. | The [`Frame` declaration](source://src/mendi_link/mendi_v4_pb2.pyi#Frame) lists the available Python fields. Regenerate both files from the schema using the [development instructions](source://README.md). |
| [`src/mendi_link/hemoglobin.py`](source://src/mendi_link/hemoglobin.py) | Calibration validation, ambient subtraction, and conversion to ΔHbO and ΔHbR. | [`HemoglobinCalibration.estimate()`](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate) implements the conversion. |
| [`docs/examples/stream_hemoglobin.py`](source://docs/examples/stream_hemoglobin.py) | Example terminal program that loads TOML calibration and prints CSV rows. | [`main()`](source://docs/examples/stream_hemoglobin.py#main) handles arguments and calibration. [`stream()`](source://docs/examples/stream_hemoglobin.py#stream) manages live capture and the baseline. |
| [`tests/test_client.py`](source://tests/test_client.py) and [`tests/test_hemoglobin.py`](source://tests/test_hemoglobin.py) | Recorded payload decoding, mocked BLE lifecycle tests, and synthetic concentration checks. | See [repeated optical requests](source://tests/test_client.py#StreamTests.test_optical_requests_repeat_and_cleanup) and [recovery of known changes](source://tests/test_hemoglobin.py#HemoglobinTests.test_recovers_known_concentration_changes). |
| [`mkdocs.yml`](source://mkdocs.yml) and [`scripts/check_docs.py`](source://scripts/check_docs.py) | Site navigation and build checks for frontmatter, examples, and source links. | Build with `mkdocs build --strict`. |

## Trace a frame from the headband

1. [`connect()`](source://src/mendi_link/client.py#connect) selects a device, opens Bleak's connection context, and checks for the V4 service before yielding a [`Mendi` session](source://src/mendi_link/client.py#Mendi).
2. [`Mendi.frame()`](source://src/mendi_link/client.py#Mendi.frame) reads ABB1 once. [`Mendi.frames()`](source://src/mendi_link/client.py#Mendi.frames) subscribes to ABB1 and buffers incoming bytes. In request mode, the [request loop](source://src/mendi_link/client.py#Mendi.frames.request_frames) cycles ABB5 while ABB4 remains subscribed.
3. The frame iterator decodes each queued payload with `Frame.FromString()`. Use the [field reference](../api.md#frame) to interpret the resulting values.

Battery data follows a shorter path. [`Mendi.battery()`](source://src/mendi_link/client.py#Mendi.battery) reads ABB4, [`Battery.decode()`](source://src/mendi_link/client.py#Battery.decode) decodes the ADC payload, and [`Battery.percentage`](source://src/mendi_link/client.py#Battery.percentage) derives a rounded estimate from voltage.

## Trace a terminal reading

1. The CLI's [`stream()`](source://docs/examples/stream_hemoglobin.py#stream) opens the connection and gets the first usable frame as its baseline. [`next_estimate()`](source://docs/examples/stream_hemoglobin.py#next_estimate) skips frames with unusable optical intensities.
2. [`HemoglobinCalibration.estimate()`](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate) selects the channel, subtracts ambient counts, computes the optical density changes, and returns a [`HemoglobinChange`](source://src/mendi_link/hemoglobin.py#HemoglobinChange).
3. [`print_change()`](source://docs/examples/stream_hemoglobin.py#print_change) writes the two values as a CSV row. The [terminal guide](../how-to/hemoglobin-cli.md) documents how to run it.

Links on a tagged documentation release point to the source at that tag. During a documentation build, MkDocs resolves each named Python definition to its current line and fails if a referenced file or definition is missing.
