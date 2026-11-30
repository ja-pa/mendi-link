---
title: Print HbO and HbR in the terminal
description: Run a Python CLI example with synthetic frames or a calibrated headband.
sidebar_position: 8
---

# Print HbO and HbR in the terminal

Install `mendi-link` as shown in [Quick start](../quickstart.md#install-the-release-wheel) and save [stream_hemoglobin.py](../examples/stream_hemoglobin.py) in your working directory.

## Check the example without hardware

```sh
python stream_hemoglobin.py --demo
```

```csv
delta_hbo_um,delta_hbr_um
+8.00,-3.00
```

The demo uses synthetic input. Its coefficients and path lengths are examples for the test calculation.

## Measure with a calibrated headband

1. Create `calibration.toml` using this template. Uncomment each key and enter its numeric value for the chosen channel.

   ```toml
   [calibration]
   # ir_hbo =
   # ir_hbr =
   # red_hbo =
   # red_hbr =
   # ir_path_cm =
   # red_path_cm =
   ```

   | Key | Meaning |
   | --- | --- |
   | `ir_hbo`, `ir_hbr` | Decadic molar extinction coefficients at the IR wavelength in M⁻¹ cm⁻¹. |
   | `red_hbo`, `red_hbr` | Decadic molar extinction coefficients at the red wavelength in M⁻¹ cm⁻¹. |
   | `ir_path_cm`, `red_path_cm` | Effective optical path lengths in cm for IR and red. |

2. Power on and position the headband so that the optical contact is stable.
3. Run the example with your calibration:

```sh
python stream_hemoglobin.py --calibration calibration.toml --channel left --samples 5
```

Use `right` or `pulse` when your calibration is for that detector. The example requests optical frames by default. Add `--passive` if your headband already sends continuous ABB1 notifications.

The first frame with positive ambient-corrected IR and red sets the baseline. Each subsequent usable frame produces one CSV row with **ΔHbO and ΔHbR in µmol/L**. Keep the headband position and LED settings fixed. The script skips frames with unusable intensities and exits if it waits more than 20 seconds for a usable frame. See [troubleshooting](troubleshoot.md#the-headband-connects-but-no-optical-frames-arrive) if no readings appear.

To adapt the script, follow [the terminal data flow](../explanation/codebase.md#trace-a-terminal-reading) through the capture loop, estimator, and CSV output.
