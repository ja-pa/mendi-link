---
title: Run an offline measurement
description: Construct synthetic Frame objects and verify Modified Beer-Lambert hemoglobin calculations by hand.
sidebar_position: 3
---

# Run an offline measurement

You do not need a physical headband or Bluetooth adapter to develop and test signal-processing code with `mendi-link`. Because [`Frame`](../api.md#frame-protobuf-message) is a standard Protocol Buffers class, you can construct synthetic frames in memory and feed them directly into [`HemoglobinCalibration.estimate()`](../api.md#mendi_link.hemoglobin.HemoglobinCalibration.estimate).

In this tutorial you will:

1. Verify a decoupled one-chromophore calculation by hand.
2. Run a realistic two-wavelength coupled calculation and confirm ambient-light rejection.
3. Observe how `estimate()` guards against invalid dark/saturated optical frames.

---

## Step 1: Check a calculation you can verify in your head

After [installing `mendi-link`](../quickstart.md#step-1-install-mendi-link), save the following script as `offline_basic.py`.

We choose diagonal extinction coefficients (`1000 M⁻¹ cm⁻¹` on the main diagonal, `0` off-diagonal) and `10 cm` effective path lengths so the math reduces to a single base-10 logarithm:

```python
from mendi_link import Frame, HemoglobinCalibration

# Synthetic diagonal calibration: IR senses only HbO, Red senses only HbR
model = HemoglobinCalibration(
    ir_hbo=1000.0,
    ir_hbr=0.0,
    red_hbo=0.0,
    red_hbr=1000.0,
    ir_path_cm=10.0,
    red_path_cm=10.0,
)

# Baseline: corrected IR = 1100 - 100 = 1000, corrected Red = 1100 - 100 = 1000
baseline = Frame(ir_left=1100, red_left=1100, ambient_left=100)

# Sample: corrected IR drops 10x to 100; corrected Red stays at 1000
sample = Frame(ir_left=200, red_left=1100, ambient_left=100)

change = model.estimate(sample, baseline=baseline, channel="left")
print(f"ΔHbO = {change.delta_hbo_um:+.1f} µM, ΔHbR = {change.delta_hbr_um:+.1f} µM")

# Identity check: comparing baseline against itself always yields zero
zero = model.estimate(baseline, baseline=baseline, channel="left")
print(f"Self = {zero.delta_hbo_um:+.1f} µM, {zero.delta_hbr_um:+.1f} µM")
```

Run `python offline_basic.py`:

```text
ΔHbO = +100.0 µM, ΔHbR = +0.0 µM
Self = +0.0 µM, +0.0 µM
```

### Why the answer is `+100.0 µM`

1. **Ambient subtraction:** On `left`, baseline IR intensity is $I_{0,\text{IR}} = 1100 - 100 = 1000$ counts, and sample IR intensity is $I_{\text{IR}} = 200 - 100 = 100$ counts.
2. **Optical density change:** Attenuation increased tenfold, so $\Delta\text{OD}_{\text{IR}} = \log_{10}(1000 / 100) = 1.0$.
3. **Path-length & extinction scaling:** Dividing $\Delta\text{OD}_{\text{IR}} = 1.0$ by $L_{\text{IR}} = 10\text{ cm}$ and $\varepsilon_{\text{IR,HbO}} = 1000\text{ M}^{-1}\text{cm}^{-1}$ gives $10^{-4}\text{ mol/L} = +100.0\text{ }\mu\text{mol/L}$.

---

## Step 2: Coupled wavelengths and ambient-light rejection

In real tissue, **both** $\text{HbO}_2$ and $\text{HbR}$ absorb light at both wavelengths—$\text{HbO}_2$ absorbs more strongly in the infrared (~800–850 nm), while $\text{HbR}$ absorbs more strongly in the red (~660 nm). Additionally, room lighting (`ambient_*`) can shift between frames.

Save this coupled simulation as `offline_coupled.py`:

```python
from mendi_link import Frame, HemoglobinCalibration

calibration = HemoglobinCalibration(
    ir_hbo=1000.0,
    ir_hbr=400.0,
    red_hbo=200.0,
    red_hbr=1200.0,
    ir_path_cm=12.0,
    red_path_cm=9.0,
)

baseline = Frame(ir_right=1_010_000, red_right=1_010_000, ambient_right=10_000)

# Simulate +8.0 µM ΔHbO and -3.0 µM ΔHbR while ambient light jumps 5x (10k -> 50k)
ir_tissue = round(1_000_000 * 10 ** (-12.0 * (1000.0 * 8e-6 + 400.0 * -3e-6)))
red_tissue = round(1_000_000 * 10 ** (-9.0 * (200.0 * 8e-6 + 1200.0 * -3e-6)))

active_frame = Frame(
    ir_right=ir_tissue + 50_000,
    red_right=red_tissue + 50_000,
    ambient_right=50_000,
)

result = calibration.estimate(active_frame, baseline=baseline, channel="right")
print(f"Recovered right channel: ΔHbO = {result.delta_hbo_um:+.2f} µM, ΔHbR = {result.delta_hbr_um:+.2f} µM")
```

Run `python offline_coupled.py`:

```text
Recovered right channel: ΔHbO = +8.00 µM, ΔHbR = -3.00 µM
```

Even though `ambient_right` quintupled from `10_000` to `50_000` counts, subtracting `ambient_right` per frame before taking ratios recovers the exact underlying hemodynamic shift (`+8.00 µM` $\Delta\text{HbO}_2$, `-3.00 µM` $\Delta\text{HbR}$).

---

## Step 3: Understand input validation guardrails

`HemoglobinCalibration` validates both the calibration matrix at construction time and the corrected intensities at estimation time:

```python
from mendi_link import Frame, HemoglobinCalibration

calibration = HemoglobinCalibration(
    ir_hbo=1000.0,
    ir_hbr=400.0,
    red_hbo=200.0,
    red_hbr=1200.0,
    ir_path_cm=12.0,
    red_path_cm=9.0,
)

valid_baseline = Frame(ir_left=50_000, red_left=45_000, ambient_left=2_000)
idle_frame = Frame()  # All optical counts default to 0

try:
    calibration.estimate(idle_frame, baseline=valid_baseline, channel="left")
except ValueError as err:
    print(f"Rejected unusable frame: {err}")
```

Output:

```text
Rejected unusable frame: The left channel requires positive IR and red readings after ambient subtraction
```

!!! tip "Filtering live streams"
    When streaming from real hardware, idle or poorly seated frames may occasionally have `ir_* <= ambient_*` or `red_* <= ambient_*`. Catch `ValueError` (or check `min(ir, red) > ambient` beforehand) to skip unusable frames gracefully without aborting your capture loop.

## Next steps

- Understand the physics and matrix algebra behind `estimate()` in [How a measurement is formed](../explanation/measurements.md).
- Run the bundled CLI tool in demo or live mode in [Record changes as CSV](../how-to/hemoglobin-cli.md).
