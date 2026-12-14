# mendi-link

Unofficial, fully typed asynchronous Python client and fNIRS toolkit for **Mendi V4** headbands over Bluetooth Low Energy (BLE).

**[Documentation](https://ja-pa.github.io/mendi-link/)** · **[API Reference](https://ja-pa.github.io/mendi-link/api/)** · **[Protocol Spec](https://ja-pa.github.io/mendi-link/reference/protocol/)** · **[GitHub Releases](https://github.com/ja-pa/mendi-link/releases)**

---

## Highlights

- **Pure `asyncio` context managers** — Deterministic BLE connection and GATT notification teardown via [Bleak](https://bleak.readthedocs.io/).
- **Active & passive optical capture** — Built-in `request_optical=True` native stream (`ABB2` start/stop, `ABB1` frames) for V4 firmware/OS setups (including Windows) that do not stream optical frames passively, backed by a bounded drop-oldest ring buffer.
- **Recording metadata** — `timed_frames()` pairs each frame with its host receipt time, sequence number and cumulative queue losses.
- **Typed Protocol Buffers models** — Pre-generated `Frame` and `Battery` types with PEP 561 `py.typed` annotations and `.pyi` stubs (no `protoc` needed at install time).
- **Modified Beer–Lambert solver** — Validated dual-wavelength $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ concentration-change estimator (`HemoglobinCalibration`) with per-frame ambient light subtraction across `left`, `right`, and `pulse` channels.

```mermaid
flowchart LR
    HW["Mendi V4 Headband<br/>Optical · 6-Axis IMU · Temp · Battery"] <-->|"BLE GATT<br/>ABB2 control · ABB1 frames<br/>ABB6 · ABB4 notifications"| CLIENT["mendi_link.connect()<br/>Async Mendi Session"]
    CLIENT --> MODELS["Frame · TimedFrame · Battery"]
    MODELS --> MBLL["HemoglobinCalibration.estimate()<br/>ΔHbO & ΔHbR (µmol/L)"]
```

---

## Requirements & installation

Requires **Python 3.11+**, a Bluetooth LE adapter, and a powered-on Mendi V4 headband in range. Close the official Mendi mobile app beforehand so it does not hold the headband's BLE connection.

Install from a source checkout:

```sh
python -m pip install .
```

Or install a prebuilt `.whl` from [GitHub Releases](https://github.com/ja-pa/mendi-link/releases):

```sh
python -m pip install mendi_link-0.1.7-py3-none-any.whl
```

---

## Quick start

### 1. Read battery telemetry and a sensor snapshot

```python
import asyncio
from mendi_link import connect


async def main() -> None:
    async with asyncio.timeout(25):
        async with connect() as headband:
            battery = await headband.battery()
            print(f"Battery: {battery.voltage_mv} mV (~{battery.percentage}%)")

            frame = await headband.frame()
            print(f"Temperature: {frame.temperature_c:.2f} °C, Accel X: {frame.acc_x}")


asyncio.run(main())
```

### 2. Stream live optical frames

Pass `request_optical=True` to start native optical sampling with the sequence captured from the Android app on V4 firmware 1.0.1. Exiting the context stops sampling. Use `headband.frames()` for passive subscriptions.

On Windows, active sampling requests the WinRT throughput-optimized Bluetooth connection profile for the duration of the stream. Windows releases the preference when the stream closes. Actual delivery depends on the adapter and the connection.

```python
import asyncio
from mendi_link import connect


async def stream_optical() -> None:
    async with connect() as headband:
        async with asyncio.timeout(20):
            async with headband.frames(request_optical=True) as frames:
                for _ in range(3):
                    frame = await anext(frames)
                    print(frame.ir_left, frame.red_left, frame.ambient_left)


asyncio.run(stream_optical())
```

### 3. Measure delivery and detect queue losses

For recordings, use `timed_frames()` in place of `frames()`. Keep the metadata alongside the sensor values, especially when writing to disk or plotting in real time.

```python
import asyncio
from mendi_link import connect


async def record() -> None:
    async with connect() as headband:
        async with asyncio.timeout(15):
            async with headband.timed_frames(request_optical=True) as stream:
                first = await anext(stream)
                for _ in range(100):
                    last = await anext(stream)
                elapsed = (last.received_ns - first.received_ns) / 1e9
                if elapsed > 0:
                    print(f"{100 / elapsed:.2f} delivered frames/s")
                print(f"Host queue drops: {last.queue_dropped_total}")


asyncio.run(record())
```

`received_ns` timestamps the host callback. Bluetooth can deliver frames in bursts, and a delivered frame can contain idle or repeated optical counts. For a recording example that preserves timing and sequence numbers, see [Record and replay](docs/how-to/custom-pipeline.md#4-record-and-replay-raw-protobuf-frames).

**Upgrading from 0.1.5** — Keep `request_optical=True` and remove `request_pause` from calls. The device now streams continuously. The old argument still accepts finite positive values but has no effect on cadence. Throttle display updates separately and check [capture timing](docs/optical-data.md#measure-delivery-and-queue-losses) before choosing a sample count for a baseline.

### 4. Estimate $\Delta\text{HbO}_2$ and $\Delta\text{HbR}$ changes

`HemoglobinCalibration.estimate()` applies the [Modified Beer–Lambert Law](https://doi.org/10.1088/0031-9155/33/12/008) to `"left"`, `"right"`, or `"pulse"`. It subtracts `ambient_<channel>` from `ir_<channel>` and `red_<channel>`, computes $\Delta\text{OD}_\lambda = \log_{10}(I_{0,\lambda} / I_\lambda)$ at both wavelengths, and returns `delta_hbo_um` and `delta_hbr_um` in micromoles per litre ($\mu\text{M}$) relative to `baseline`:

```python
from mendi_link import Frame, HemoglobinCalibration


def left_hemoglobin_change(
    frame: Frame, baseline: Frame, calibration: HemoglobinCalibration
) -> tuple[float, float]:
    change = calibration.estimate(frame, baseline=baseline, channel="left")
    return change.delta_hbo_um, change.delta_hbr_um
```

You can also stream signed CSV rows directly from the terminal with [`docs/examples/stream_hemoglobin.py`](docs/examples/stream_hemoglobin.py):

```sh
# Offline self-check (no Bluetooth hardware needed)
python docs/examples/stream_hemoglobin.py --demo

# Live capture using a [calibration] TOML file
python docs/examples/stream_hemoglobin.py --calibration calibration.toml --channel left --samples 10 > changes.csv
```

> **Note:** Supply decadic molar extinction coefficients (`ir_hbo`, `ir_hbr`, `red_hbo`, `red_hbr` in $\text{M}^{-1}\,\text{cm}^{-1}$) and effective optical path lengths (`ir_path_cm`, `red_path_cm` in $\text{cm}$) matching your optode spacing and wavelengths. Estimates reflect relative concentration changes and are sensitive to motion artifacts and skin contact; they have been verified against synthetic forward models and have not yet been validated against clinical reference instruments on Mendi hardware.

---

### Experimental pulse rate in BPM

Pass 16 seconds of consecutive `TimedFrame` samples to `estimate_heart_rate`.
Read `result.bpm` when the two pulse wavelengths and at least one forehead
IR channel agree. A missing estimate is returned as `None`. Motion can affect
all channels together. See the [streaming example](docs/optical-data.md#experimental-heart-rate).

### Experimental breathing rate from motion

Use `estimate_breathing_rate` with a minute of consecutive `TimedFrame` samples
while seated and still. It returns a possible breathing rhythm from the
accelerometer or `None` if the signal fails quality checks. Rhythmic head motion
can mimic breathing. This feature has no independent respiratory validation.
See the [streaming example and limitations](docs/optical-data.md#experimental-breathing-rate).

## Public API summary

| Call | Behavior |
| --- | --- |
| `await discover(timeout=10.0)` | Scans for BLE advertisements exposing service `fc3eabb0-…` or a name starting with `"Mendi"`. Returns `list[BLEDevice]` (`[]` if none found). |
| `async with connect(device=None, *, timeout=10.0) as headband` | Connects to the first discovered headband, a `BLEDevice`, or a MAC/UUID string. Raises `TimeoutError` if discovery finds no match or `ValueError` if the V4 GATT service is absent. |
| `await headband.battery()` | Reads `ABB4` into `Battery(voltage_mv, charging, usb_connected)` with linear `percentage` (`3600 mV` → `0%`, `4100 mV` → `100%`). |
| `await headband.frame()` | Reads a single `Frame` snapshot from `ABB1` (`acc_x/y/z`, `ang_x/y/z`, `temperature_c`, `ir_*`, `red_*`, `ambient_*`). |
| `async with headband.frames(capacity=128, *, request_optical=False, request_pause=2.0) as frames` | Streams `ABB1` notifications through a bounded drop-oldest queue. Supports one active subscription per session. |
| `async with headband.timed_frames(request_optical=True) as stream` | Same options as `frames()`. Yields `TimedFrame(frame, received_ns, sequence_number, queue_dropped_total)`. Both methods share one subscription slot. |
| `estimate_heart_rate(samples)` | Returns `HeartRateEstimate(bpm, agreeing_channels, window_seconds)` or `None`. |
| `estimate_breathing_rate(samples)` | Returns `BreathingEstimate(breaths_per_minute, agreeing_axes, window_seconds)` or `None`. |
| `calibration.estimate(frame, *, baseline, channel="left")` | Computes `HemoglobinChange(delta_hbo_um, delta_hbr_um)` in $\mu\text{mol/L}$. Raises `ValueError` on non-positive ambient-corrected counts. |

---

## Documentation

Full tutorials, how-to guides, architecture diagrams, and wire protocol tables live in [`docs/`](docs/) and are published at **[ja-pa.github.io/mendi-link](https://ja-pa.github.io/mendi-link/)**. To build or preview locally:

```sh
python -m pip install -e ".[docs]"
python -m mkdocs build --strict
python -m mkdocs serve
```

---

## Development & releases

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
uv build
uvx twine check --strict dist/*
```

Regenerate Protocol Buffers runtime bindings and `.pyi` type stubs from [`protocol/mendi_v4.proto`](protocol/mendi_v4.proto) with:

```sh
uvx --from grpcio-tools==1.73.1 python -m grpc_tools.protoc \
  -Imendi_link=protocol --python_out=src --pyi_out=src mendi_link/mendi_v4.proto
```

Pushing a `vX.Y.Z` git tag matching `project.version` in [`pyproject.toml`](pyproject.toml) triggers the release workflow, which tests the built wheel, publishes wheel + sdist assets to [GitHub Releases](https://github.com/ja-pa/mendi-link/releases), and deploys the matching MkDocs site to GitHub Pages.

---

## License & acknowledgments

Released under the [MIT License](LICENSE). `mendi-link` builds upon community protocol work from:

- The [`mendi` Rust crate](https://docs.rs/crate/mendi/0.0.2) — V4 Protocol Buffers definitions and linear battery percentage curve ([MIT notice](LICENSES/mendi-rust-MIT.txt)).
- [`mendi-ble-python`](https://github.com/BioMycoBit/mendi-ble-python) — BLE device advertisement discovery patterns.
