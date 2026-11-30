---
title: Record changes as CSV
description: Run the example script with your detector calibration.
sidebar_position: 5
---

# Record changes as CSV

[Install the client](../quickstart.md#install-the-release-wheel) and save [stream_hemoglobin.py](../examples/stream_hemoglobin.py) in your working directory. Check the script and CSV format with synthetic frames.

```sh
python stream_hemoglobin.py --demo
```

```csv
delta_hbo_um,delta_hbr_um
+8.00,-3.00
```

For a live capture, create `calibration.toml` with a `[calibration]` table. Enter all six keys as TOML numbers using values from your detector calibration.

| Keys | Required values |
| --- | --- |
| `ir_hbo`, `ir_hbr` | Decadic extinction coefficients for HbO and HbR at the infrared wavelength, in M⁻¹ cm⁻¹ |
| `red_hbo`, `red_hbr` | Corresponding coefficients at the red wavelength, in M⁻¹ cm⁻¹ |
| `ir_path_cm`, `red_path_cm` | Effective path lengths in cm for each wavelength |

```sh
python stream_hemoglobin.py --calibration calibration.toml --channel left --samples 5 > changes.csv
```

The first usable frame establishes the baseline. Each of the next five usable frames adds one CSV row in µmol/L. Choose `left` (default), `right`, or `pulse` to match your calibration. Add `--passive` for continuous notifications. Setup has a 25-second deadline, and each usable frame has a 20-second deadline. If capture ends early, check the terminal error and count the rows before using the file.
