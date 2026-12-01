# mendi-link

Unofficial asynchronous Python client for Mendi V4 headbands. It requires Python 3.11 or later, a Bluetooth LE adapter, and a powered-on headband in range. Close the Mendi app if it already has a connection to the headband.

Install from a source checkout:

```sh
python -m pip install .
```

## Quick start

```python
import asyncio

from mendi_link import connect


async def main():
    async with connect() as headband:
        battery = await headband.battery()
        print(f"{battery.voltage_mv} mV, about {battery.percentage}%")

        frame = await headband.frame()
        print(f"{frame.temperature_c} °C, accelerometer X: {frame.acc_x}")


asyncio.run(main())
```

## API

- `await discover(timeout=10)` scans for the V4 service UUID or a name beginning with “Mendi” and returns matching Bleak devices. An empty list means none were found.
- `async with connect(device=None, timeout=10) as headband` connects to the first match, a device from `discover()`, or a Bluetooth address (a device UUID on macOS). If automatic discovery finds no match, it raises `TimeoutError`. The timeout configures discovery and is passed to Bleak. Use `asyncio.timeout()` to bound the entire operation. A device without the V4 service raises `ValueError`.
- `await headband.battery()` reads ABB4. `Battery` exposes `voltage_mv`, `charging`, `usb_connected`, and `percentage`. The percentage is a rounded linear estimate from 3600 mV (0%) to 4100 mV (100%). An absent or zero voltage raises `ValueError`.
- `await headband.frame()` reads the current ABB1 snapshot as a protobuf `Frame`. An idle sensor can return a snapshot containing only motion and temperature.
- `async with headband.frames(capacity=128) as frames` streams ABB1 notifications. Use one subscription and one consumer per connection. A full buffer drops the oldest pending frame. Disconnection ends iteration. A connected device can remain silent, so set a timeout if the application needs a deadline.

BLE errors propagate from Bleak. Invalid protobuf wire data raises `google.protobuf.message.DecodeError`. Frame fields omitted on the wire default to zero. Motion and optical channels are raw counts, and `temperature_c` is in degrees Celsius.

### Requesting optical frames

On the Mendi V4 headband tested with Windows, enabling ABB5 notifications prompted the device to send an optical frame on ABB1. Use `request_optical=True` to repeat that request. The client keeps ABB4 notifications enabled during the session. For each request it enables ABB5 notifications, waits up to three seconds for an ABB1 frame, disables ABB5 notifications, and pauses for two seconds by default before requesting again. Set `request_pause=1.0` for a one-second pause. Actual frame intervals also include the device response and Bluetooth overhead. The measurements come from ABB1. ABB5 carries diagnostics. Use the default `frames()` on devices that already stream continuously.

```python
async with connect() as headband:
    async with asyncio.timeout(20):
        async with headband.frames(request_optical=True) as frames:
            for _ in range(3):
                frame = await anext(frames)
                print(frame.ir_left, frame.red_left, frame.ambient_left)
```

### Estimating changes in HbO and HbR

`HemoglobinCalibration.estimate()` applies the [modified Beer–Lambert law](https://doi.org/10.1088/0031-9155/33/12/008) to one channel (`left`, `right`, or `pulse`). It subtracts ambient counts at each frame, calculates the change in optical density with `log10(baseline / current)` at both wavelengths, and returns `delta_hbo_um` and `delta_hbr_um` in micromoles per litre (µM) relative to the supplied baseline. A frame or baseline with nonpositive corrected IR or red counts raises `ValueError`.

Create a `HemoglobinCalibration` with the decadic molar extinction coefficients for the device's IR and red wavelengths (`ir_hbo`, `ir_hbr`, `red_hbo`, `red_hbr`, in M⁻¹ cm⁻¹) and the effective path lengths for the channel (`ir_path_cm`, `red_path_cm`, in cm). These inputs are required because the V4 frame contains raw counts and the public protocol schema does not specify calibration values. Choose a stable baseline with the headband in the same position and with the same optical settings as the measurement.

```python
from mendi_link import Frame, HemoglobinCalibration


def left_hemoglobin_change(
    frame: Frame, baseline: Frame, calibration: HemoglobinCalibration
) -> tuple[float, float]:
    change = calibration.estimate(frame, baseline=baseline, channel="left")
    return change.delta_hbo_um, change.delta_hbr_um
```

The result estimates a concentration change. Motion artifacts, poor contact, and changes to LED intensity can affect the estimate. The conversion has been tested with known inputs and has yet to be validated against reference measurements on Mendi hardware.

## Documentation

The MkDocs sources are in [docs/](docs/). Build the HTML into `site/`, or run the local preview server:

```sh
python -m pip install ".[docs]"
python -m mkdocs build --strict
python -m mkdocs serve
```

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests
uv build
uvx twine check --strict dist/*
```

The wheel contains generated protobuf bindings and type stubs. The source distribution also includes the schema and unit tests. Regenerate both bindings with:

```sh
uvx --from grpcio-tools==1.73.1 python -m grpc_tools.protoc -Imendi_link=protocol --python_out=src --pyi_out=src mendi_link/mendi_v4.proto
```

## GitHub releases

CI runs on pull requests and pushes to `main`. Before tagging the first release, install the built wheel and confirm that `frames(request_optical=True)` returns several successive optical frames on the headband.

Push a `vX.Y.Z` tag that matches `project.version` in `pyproject.toml`. The release workflow tests the wheel, attaches it and the source archive to the GitHub Release, and deploys the matching MkDocs build to GitHub Pages. The first release (`v0.1.0`) is marked as a pre-release. Download the wheel from Releases and install it with `python -m pip install <wheel-file>`. [GitHub Releases](https://github.com/ja-pa/mendi-link/releases) · [Documentation](https://ja-pa.github.io/mendi-link/)

## License

mendi-link is released under the [MIT License](LICENSE).

## Acknowledgments

mendi-link builds on two projects:

- The [mendi Rust crate](https://docs.rs/crate/mendi/0.0.2) provided the V4 protocol definitions and battery estimate. Its [MIT notice](LICENSES/mendi-rust-MIT.txt) is included with this project.
- The [mendi-ble-python](https://github.com/BioMycoBit/mendi-ble-python) project informed Bluetooth device discovery.
