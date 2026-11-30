---
title: Run an offline measurement
description: Calculate a known concentration change from synthetic frames.
sidebar_position: 3
---

# Run an offline measurement

[Install the wheel](../quickstart.md#install-the-release-wheel), then save this as `offline.py`. The coefficients are synthetic and chosen so you can check the answer by hand.

```python
from mendi_link import Frame, HemoglobinCalibration

model = HemoglobinCalibration(
    ir_hbo=1000, ir_hbr=0, red_hbo=0, red_hbr=1000,
    ir_path_cm=10, red_path_cm=10,
)
reference = Frame(ir_left=1100, red_left=1100, ambient_left=100)
sample = Frame(ir_left=200, red_left=1100, ambient_left=100)
change = model.estimate(sample, baseline=reference)
print(f"{change.delta_hbo_um:.1f}, {change.delta_hbr_um:.1f}")
```

Run `python offline.py`. Expect `100.0, 0.0` in µmol/L. After ambient subtraction, IR falls from 1000 to 100 counts. The ratio of ten gives a base-ten optical density change of one. In this example only HbO contributes at the IR wavelength.

Pass `reference` as both frames and run again. Both changes become zero. To apply the calculation to headband data, use extinction coefficients for the actual wavelengths and effective path lengths for your detector. See [the measurement model](../explanation/measurements.md).
