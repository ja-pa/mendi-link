---
title: How a measurement is formed
description: Understand BLE GATT optical trigger mechanics, ambient dark subtraction, and the Modified Beer-Lambert Law.
sidebar_position: 11
---

# How a measurement is formed

Converting a Bluetooth Low Energy notification from a Mendi V4 headband into a concentration change in micromoles per litre ($\mu\text{mol/L}$) involves two distinct stages:

1. **Acquisition:** Triggering and receiving raw photodiode counts over GATT characteristics `ABB1`, `ABB4`, and `ABB5`.
2. **Spectroscopy:** Removing ambient background light and inverting the dual-wavelength **Modified Beer–Lambert Law (MBLL)** relative to a stable resting baseline.

---

## 1. Where the optical counts come from

The headband exposes sensor frames on GATT characteristic `ABB1` and battery telemetry on `ABB4`. On Mendi V4 units tested on Windows, subscribing passively to `ABB1` alone does not always start the optical LED sampling cycle; however, enabling notifications on the diagnostics characteristic (`ABB5`) while `ABB4` is subscribed reliably prompts the firmware to emit an optical measurement frame on `ABB1`.

When you call `headband.frames(request_optical=True, request_pause=2.0)`, `mendi-link` automates that exact handshake in a background task:

```mermaid
sequenceDiagram
    autonumber
    participant Client as mendi-link (BleakClient)
    participant V4 as Mendi V4 Firmware

    Client->>V4: start_notify(ABB1, receive)
    Client->>V4: start_notify(ABB4, ignore_notification)

    loop Each optical request cycle
        Client->>V4: start_notify(ABB5, ignore_notification)
        Note over V4: Fires IR LED, Red LED, and dark window
        V4-->>Client: ABB1 Notify (serialized Frame bytes)
        Client->>V4: stop_notify(ABB5)
        Note over Client: Wait request_pause seconds (default 2.0 s)
    end

    Client->>V4: stop_notify(ABB4)
    Client->>V4: stop_notify(ABB1)
```

If an `ABB1` frame does not arrive within **3.0 seconds** of enabling `ABB5`, `mendi-link` still unsubscribes from `ABB5` inside a `finally` block, waits `request_pause` seconds, and tries again. Because BLE connection intervals and firmware scheduling vary slightly from cycle to cycle, treat frame arrival times as quasi-periodic rather than locked to a fixed crystal sample rate.

---

## 2. Dual-wavelength tissue optics & dark subtraction

![Mendi V4 dual-wavelength fNIRS optical path and ambient subtraction](../assets/diagrams/fnirs-optical-path.svg)

Continuous-wave functional near-infrared spectroscopy (CW-fNIRS) shines light at two wavelengths into the forehead and measures how much back-scattered light reaches a photodiode placed a distance $d$ away:

- **Infrared light (`ir_*`)** penetrates slightly deeper and is absorbed more strongly by **oxygenated hemoglobin ($\text{HbO}_2$)** than by deoxygenated hemoglobin above the ~800 nm isosbestic point.
- **Red light (`red_*`)** is absorbed much more strongly by **deoxygenated hemoglobin ($\text{HbR}$)**.
- **Ambient measurement (`ambient_*`)** samples the photodiode with **both LEDs turned off**, capturing room light leaking around the headband cushion plus detector dark offset.

For the selected channel (`"left"`, `"right"`, or `"pulse"`), [`_intensities()`](source://src/mendi_link/hemoglobin.py#_intensities) subtracts that frame's ambient count from both active readings:

$$I_{\text{IR}} = \texttt{ir\_*} - \texttt{ambient\_*}, \qquad I_{\text{Red}} = \texttt{red\_*} - \texttt{ambient\_*}$$

Both $I_{\text{IR}}$ and $I_{\text{Red}}$ must be strictly positive ($> 0$) in both the baseline frame and the current frame; otherwise `estimate()` raises `ValueError`.

---

## 3. Solving the Modified Beer–Lambert Law

```mermaid
flowchart LR
    RAW["Frame Counts<br/>ir_*, red_*, ambient_*"] --> SUB["Ambient Subtraction<br/>I_λ = raw_λ − ambient"]
    SUB --> OD["Optical Density Change<br/>ΔOD_λ = log10(I_0,λ / I_λ)"]
    OD --> PATH["Path Normalization<br/>Δμ_λ = ΔOD_λ / L_λ"]
    PATH --> SOLVE["2×2 Extinction Inverse<br/>× 10⁶ → µmol/L"]
    SOLVE --> OUT["HemoglobinChange<br/>delta_hbo_um, delta_hbr_um"]
```

In highly scattering biological tissue, photons do not travel in a straight line of length $d$; instead they follow a diffusive "banana-shaped" trajectory with mean **effective optical path length** $L_\lambda = d \cdot \text{DPF}_\lambda$ (in $\text{cm}$), where $\text{DPF}_\lambda$ is the differential pathlength factor ([Delpy et al., 1988](https://doi.org/10.1088/0031-9155/33/12/008)).

Assuming tissue scattering remains constant between the resting baseline frame ($I_{0,\lambda}$) and the current frame ($I_\lambda$), the decadic change in optical density at wavelength $\lambda \in \{\text{IR}, \text{Red}\}$ is:

$$\Delta\text{OD}_\lambda = \log_{10}\!\left(\frac{I_{0,\lambda}}{I_\lambda}\right)$$

Notice the sign: **more chromophore absorption** reduces detected light ($I_\lambda < I_{0,\lambda}$), producing a **positive** $\Delta\text{OD}_\lambda$.

By Beer–Lambert superposition across the two dominant chromophores ($\text{HbO}_2$ and $\text{HbR}$):

$$\begin{bmatrix} \Delta\text{OD}_{\text{IR}} / L_{\text{IR}} \\ \Delta\text{OD}_{\text{Red}} / L_{\text{Red}} \end{bmatrix} = \begin{bmatrix} \varepsilon_{\text{IR,HbO}} & \varepsilon_{\text{IR,HbR}} \\ \varepsilon_{\text{Red,HbO}} & \varepsilon_{\text{Red,HbR}} \end{bmatrix} \begin{bmatrix} \Delta c_{\text{HbO}} \\ \Delta c_{\text{HbR}} \end{bmatrix}$$

where $\varepsilon_{\lambda,X}$ are decadic molar extinction coefficients in $\text{M}^{-1}\,\text{cm}^{-1}$ and $\Delta c_X$ are molar concentration changes in $\text{mol/L}$ ($\text{M}$).

[`HemoglobinCalibration.estimate()`](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate) computes the $2\times 2$ determinant:

$$D = \varepsilon_{\text{IR,HbO}}\,\varepsilon_{\text{Red,HbR}} - \varepsilon_{\text{IR,HbR}}\,\varepsilon_{\text{Red,HbO}} \neq 0$$

inverts the system analytically via Cramer's rule, and scales by $10^6$ to report micromoles per litre ($\mu\text{mol/L}$, or $\mu\text{M}$):

$$\Delta c_{\text{HbO}}\,[\mu\text{M}] = \frac{10^6}{D}\left(\frac{\Delta\text{OD}_{\text{IR}}}{L_{\text{IR}}}\,\varepsilon_{\text{Red,HbR}} - \frac{\Delta\text{OD}_{\text{Red}}}{L_{\text{Red}}}\,\varepsilon_{\text{IR,HbR}}\right)$$

$$\Delta c_{\text{HbR}}\,[\mu\text{M}] = \frac{10^6}{D}\left(\varepsilon_{\text{IR,HbO}}\,\frac{\Delta\text{OD}_{\text{Red}}}{L_{\text{Red}}} - \varepsilon_{\text{Red,HbO}}\,\frac{\Delta\text{OD}_{\text{IR}}}{L_{\text{IR}}}\right)$$

---

## 4. Practical assumptions & experimental care

Keep four physical constraints in mind when interpreting [`HemoglobinChange`](../api.md#mendi_link.hemoglobin.HemoglobinChange) values:

1. **Relative changes only ($\Delta c$), never absolute saturation:** Uncalibrated LED radiant power and photodetector gain cancel inside the ratio $I_{0,\lambda} / I_\lambda$ *only* so long as LED drive current and optode placement stay constant between `baseline` and `frame`.
2. **Coupling shifts mimic absorption:** If the headband slides on the forehead or eyebrows lift, skin-optode coupling changes $I_\lambda$ across both wavelengths simultaneously. Pair optical streams with the onboard IMU (`acc_*`, `ang_*`) as shown in [Build a real-time pipeline](../how-to/custom-pipeline.md).
3. **Superficial physiological clutter:** Photon paths traverse scalp vasculature twice (entering and leaving) and cortical tissue once. Systemic heart rate (~1 Hz), respiration (~0.2–0.3 Hz), and Mayer blood-pressure waves (~0.1 Hz) appear alongside neurovascular coupling.
4. **Hardware calibration status:** `HemoglobinCalibration` is mathematically verified against exact forward simulations ([`tests/test_hemoglobin.py`](source://tests/test_hemoglobin.py)), while Mendi V4-specific LED centroid wavelengths and DPF values remain user-supplied parameters.
