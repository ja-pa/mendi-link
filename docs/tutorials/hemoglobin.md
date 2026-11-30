---
title: Calculate a change offline
description: Run the hemoglobin estimator on two synthetic optical frames.
sidebar_position: 3
---

# Calculate a change offline

In this lesson you'll use two synthetic frames to calculate changes in HbO and HbR. Install the package as shown in [Quick start](../quickstart.md#install-the-release-wheel). The lesson runs without a headband.

Save this program as `estimate_demo.py`. The coefficients and path lengths are example inputs for the synthetic frames.

```python
from mendi_link import Frame, HemoglobinCalibration

calibration = HemoglobinCalibration(
    ir_hbo=1000,
    ir_hbr=400,
    red_hbo=200,
    red_hbr=1200,
    ir_path_cm=12,
    red_path_cm=9,
)
baseline = Frame(ir_left=1_010_000, red_left=1_010_000, ambient_left=10_000)
current = Frame(
    ir_left=50_000 + round(1_000_000 * 10 ** -0.0816),
    red_left=50_000 + round(1_000_000 * 10 ** 0.018),
    ambient_left=50_000,
)

change = calibration.estimate(current, baseline=baseline)
print(f"HbO {change.delta_hbo_um:+.2f} µmol/L")
print(f"HbR {change.delta_hbr_um:+.2f} µmol/L")
```

Run it with `python estimate_demo.py`. You should see:

```text
HbO +8.00 µmol/L
HbR -3.00 µmol/L
```

Both values describe changes from the baseline. With device-specific calibration values in hand, follow [Capture optical data](../optical-data.md) to apply the same call to live frames.
