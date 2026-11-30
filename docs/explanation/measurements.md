---
title: From BLE to HbO and HbR
description: How BLE characteristics, optical frames, and calibration fit together.
sidebar_position: 7
---

# From BLE to HbO and HbR

## BLE subscriptions

A `Mendi` session uses Bleak to communicate with the headband. ABB1 carries protobuf frames with motion, temperature, and optical channels. ABB4 carries battery telemetry, and ABB5 carries diagnostics. Reading an ABB1 snapshot and subscribing to ABB1 notifications are separate GATT operations.

| BLE characteristic | Data from the headband | How `mendi-link` uses it |
| --- | --- | --- |
| ABB1 | Sensor frame with optical counts, motion, and temperature. | `frame()` reads one snapshot. `frames()` listens for new notifications. |
| ABB4 | Battery voltage, charging state, and USB state. | `battery()` reads the value. Request mode also keeps its notifications enabled. |
| ABB5 | Diagnostics, including sensor self-test flags and a power-on battery reading. | Request mode cycles its subscription to prompt new ABB1 frames on the tested headband. The diagnostics payload stays internal. |

See the [V4 protocol schema](https://github.com/eugenehp/mendi/blob/main/proto/device_v4.proto) for the wire fields.

Passive streaming leaves the timing to the device. On the headband verified on Windows, the optical request mode kept ABB4 notifications active and toggled the ABB5 subscription to prompt new ABB1 frames. Each request waits up to three seconds for an ABB1 frame, stops ABB5 notifications, and pauses two seconds before repeating. The library discards the ABB4 and ABB5 notification payloads during this mode.

![With ABB1 and ABB4 subscribed, the client enables ABB5, waits for an ABB1 frame, disables ABB5, and pauses before repeating.](../assets/workshop/request-sequence.png)

*Read the sequence from top to bottom. Subscription requests travel to the headband, and measurement notifications return on ABB1. Workshop Manual, fig. 5, p. 19.* [Request loop](source://src/mendi_link/client.py#Mendi.frames.request_frames)

<details markdown="1">
<summary>Mermaid source for the subscription sequence</summary>

```mermaid
sequenceDiagram
    participant C as mendi-link via Bleak
    participant D as Mendi V4
    C->>D: Subscribe to ABB1 and ABB4
    loop While connected in request mode
        C->>D: Subscribe to ABB5
        D-->>C: ABB1 measurement when available
        C->>D: Unsubscribe from ABB5
        Note over C: Wait two seconds
    end
    C->>D: Unsubscribe from ABB4 and ABB1
```

</details>

## Hemoglobin estimation

Each optical channel has IR, red, and ambient counts. The estimator subtracts the ambient count from both wavelength readings in each frame. For each wavelength it computes `log10(baseline / current)` and divides by the effective optical path length. It then solves two equations for the changes in HbO and HbR using the corresponding extinction coefficients. See the [modified Beer–Lambert law](https://doi.org/10.1088/0031-9155/33/12/008).

The baseline defines zero change. Calibration depends on the wavelengths and measurement geometry. The V4 schema provides the optical fields without those parameters. Sensor motion, poor contact, and changes in LED output can affect the readings. Tests verify the numerical conversion using known synthetic inputs. Accuracy on Mendi hardware still requires comparison with reference measurements.

![IR and red counts each undergo ambient subtraction, a baseline-to-current log ratio, and path length correction. Both feed the two-equation HbO and HbR calculation.](../assets/workshop/hemoglobin-estimation.png)

*Follow one detector channel from left to right. Both wavelengths contribute to both concentration changes. Workshop Manual, fig. 6, p. 20.* [HemoglobinCalibration.estimate implementation](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate)
