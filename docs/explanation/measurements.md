---
title: How a measurement is formed
description: Understand notification timing and the baseline-relative model.
sidebar_position: 8
---

# How a measurement is formed

## Where the optical counts come from

The client reads or subscribes to ABB1 for sensor frames. ABB4 supplies battery telemetry. On the V4 tested on Windows, enabling diagnostics notifications on ABB5 prompted the headband to emit a frame on ABB1. Requested capture keeps ABB4 subscribed and repeats that trigger. It waits up to three seconds for a frame, disables ABB5 notifications, then pauses for `request_pause` seconds (default 2.0). The arrival time of each frame can vary.

![Sequence of subscriptions and optical frame delivery](../assets/workshop/request-sequence.png)

## What changes relative to baseline

For one detector, the estimator subtracts that frame’s ambient count separately from its red and infrared readings. It repeats the subtraction for the baseline. At each wavelength the change in optical density is `log10(corrected_baseline / corrected_current)`. A decrease in intensity therefore gives a positive optical density change.

![Optical readings at a detector](../assets/workshop/optical-measurement.png)

The estimator divides each density change by its effective path length and solves two linear equations for HbO and HbR. Each wavelength supplies one equation, and its two extinction coefficients determine how much each species contributes. The result is a change from the chosen baseline in µmol/L. A shift in headband contact can also change the intensities, so use a consistent detector, placement, and calibration across a comparison.

[Work through a numerical example](../tutorials/hemoglobin.md) or inspect the [estimator implementation](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate).
