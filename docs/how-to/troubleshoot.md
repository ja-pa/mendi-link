---
title: Troubleshoot a connection
description: Choose a device and diagnose BLE discovery and optical frame failures.
sidebar_position: 5
---

# Troubleshoot a connection

## The scan finds no headband

1. Check that Bluetooth is enabled and the headband is powered on and in range. Close the Mendi app if it is connected to the device.
2. Run `await discover(timeout=15)` in your coroutine. An empty list means the scan found no matching advertisement.
3. If several devices match, inspect their `name` and `address`, then pass the chosen `BLEDevice` to `connect(device)`. See [Discovery and connection](../api.md#discovery-and-connection).

## The headband connects but no optical frames arrive

1. Read `await headband.battery()` to confirm that a GATT read works. If `usb_connected` is true, disconnect USB. The tested headband returned battery data on USB but did not deliver optical notifications during that run.
2. Position the headband and use the [request mode](../optical-data.md#receive-live-frames) with a deadline. A battery read can succeed while ABB1 remains silent.
3. If frames arrive, check the values of IR, red, and ambient for the same channel. A motion-only snapshot is possible. For hemoglobin estimation, both IR and red must exceed ambient after subtraction.

## A stream times out or disconnects

Exit the `frames()` context to release its subscription before opening another one. If the BLE connection dropped, exit the `connect()` context and reconnect before subscribing again. For a bug report, include the library version, OS, headband firmware if known, USB state, request mode, and the exception or observed frame fields.
