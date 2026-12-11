---
title: Record changes as CSV
description: Configure calibration.toml and stream baseline-relative HbO and HbR changes to CSV using stream_hemoglobin.py.
sidebar_position: 6
---

# Record changes as CSV

The repository includes a ready-to-run command-line script at [`docs/examples/stream_hemoglobin.py`](source://docs/examples/stream_hemoglobin.py) that connects to a Mendi V4 headband, locks onto the first valid optical frame as a reference baseline, and writes baseline-relative $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ estimates in $\mu\text{mol/L}$ to standard output as CSV.

---

## Step 1: Verify the script offline with `--demo`

After [installing `mendi-link`](../quickstart.md#step-1-install-mendi-link), run the built-in synthetic self-check (no Bluetooth hardware needed):

```sh
python docs/examples/stream_hemoglobin.py --demo
```

Expected output:

```csv
delta_hbo_um,delta_hbr_um
+8.00,-3.00
```

---

## Step 2: Create a `calibration.toml` file

Because the Mendi V4 wire protocol transmits uncalibrated ADC counts and does not embed factory LED wavelength calibration, live estimation requires a TOML file containing a `[calibration]` table with six numeric parameters:

```toml
# calibration.toml — Replace placeholder numbers with values for your optode geometry & LEDs
[calibration]
ir_hbo = 1058.0       # Decadic extinction of HbO2 at IR wavelength (M^-1 cm^-1)
ir_hbr = 691.3        # Decadic extinction of HbR  at IR wavelength (M^-1 cm^-1)
red_hbo = 319.6       # Decadic extinction of HbO2 at Red wavelength (M^-1 cm^-1)
red_hbr = 3226.6      # Decadic extinction of HbR  at Red wavelength (M^-1 cm^-1)
ir_path_cm = 15.0     # Effective IR path length: d_cm * DPF_ir (cm)
red_path_cm = 18.0    # Effective Red path length: d_cm * DPF_red (cm)
```

!!! important "Units & decadic convention"
    - **Decadic ($\log_{10}$) vs. Napierian ($\ln$) extinction:** Published chromophore tables (such as Prahl or Cope) sometimes list specific absorption coefficients or natural-log coefficients $\mu_a$. Ensure your values are **decadic molar extinction coefficients $\varepsilon$** in $\text{M}^{-1}\,\text{cm}^{-1}$ ($\varepsilon = \varepsilon_{\ln} / \ln 10$).
    - **Effective path length:** Compute $L_\lambda = d \cdot \text{DPF}_\lambda$, where $d$ is the physical LED-to-photodiode spacing in $\text{cm}$ for the chosen channel (`left`, `right`, or `pulse`) and $\text{DPF}_\lambda$ is the dimensionless differential pathlength factor (typically ~5–6 in adult forehead tissue, varying with wavelength and age).

### Required `[calibration]` keys

| Key | Type & constraint | Physical meaning |
| --- | --- | --- |
| `ir_hbo` | `float >= 0` | Decadic molar extinction coefficient of $\text{HbO}_2$ at the infrared wavelength ($\text{M}^{-1}\,\text{cm}^{-1}$). |
| `ir_hbr` | `float >= 0` | Decadic molar extinction coefficient of $\text{HbR}$ at the infrared wavelength ($\text{M}^{-1}\,\text{cm}^{-1}$). |
| `red_hbo` | `float >= 0` | Decadic molar extinction coefficient of $\text{HbO}_2$ at the red wavelength ($\text{M}^{-1}\,\text{cm}^{-1}$). |
| `red_hbr` | `float >= 0` | Decadic molar extinction coefficient of $\text{HbR}$ at the red wavelength ($\text{M}^{-1}\,\text{cm}^{-1}$). |
| `ir_path_cm` | `float > 0` | Effective optical path length at the infrared wavelength ($\text{cm}$). |
| `red_path_cm` | `float > 0` | Effective optical path length at the red wavelength ($\text{cm}$). |

*(Note: TOML booleans or strings are rejected; all six values must be TOML integers or floats, and `ir_hbo * red_hbr != ir_hbr * red_hbo`.)*

---

## Step 3: Stream live estimates to CSV

Seat the headband steadily on your forehead, remain still while the first usable baseline frame is acquired, and redirect `stdout` to a `.csv` file:

```sh
python docs/examples/stream_hemoglobin.py \
  --calibration calibration.toml \
  --channel left \
  --samples 20 > changes.csv
```

Each row is flushed immediately (`flush=True`), so you can also pipe output live into `tee` or another analysis process while errors remain cleanly separated on `stderr`.

---

## CLI options, deadlines, and exit codes

| Flag | Default | Description |
| --- | --- | --- |
| `--demo` | — | Run offline synthetic verification and exit (mutually exclusive with `--calibration`). |
| `--calibration PATH` | — | Path to TOML file containing `[calibration]` (mutually exclusive with `--demo`). |
| `--channel {left,right,pulse}` | `left` | Optical detector channel to evaluate. Match this to your path-length calibration. |
| `--samples N` | `5` | Number of post-baseline CSV rows to emit (`N >= 1`). Total usable frames read = `N + 1`. |
| `--passive` | `False` | Use passive `ABB1` notifications (`request_optical=False`) without starting continuous sampling via `ABB2`. |

### Built-in safety timeouts & exit codes

- **Connection & subscription deadline:** `25 seconds` (`TimeoutError` if no headband is found or GATT setup stalls).
- **Per-sample deadline:** `20 seconds` per usable optical frame (frames failing ambient subtraction are skipped automatically until a valid frame arrives or the 20-second timer expires).
- **Exit codes:**
    - `0` — Completed all `--samples` estimates cleanly.
    - `1` — Runtime capture failure (`TimeoutError`, `BleakError`, `DecodeError`, early disconnect). Always inspect row count in `changes.csv` if exit code is `1`.
    - `2` — Invalid CLI arguments or malformed `calibration.toml`.
    - `130` — Interrupted by user (`Ctrl+C` / `SIGINT`).
