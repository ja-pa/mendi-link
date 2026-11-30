# mendi-link

mendi-link is an unofficial asynchronous Python client for Mendi V4 headbands. It reads battery status and sensor snapshots, receives raw optical frames, and estimates changes in oxygenated and deoxygenated hemoglobin when supplied with calibration data.

- [Quick start](quickstart.md) covers installation, choosing a device, and reading the battery and a snapshot.
- [Optical data](optical-data.md) covers passive notifications, requesting optical frames, and estimating changes in HbO and HbR.
- [API reference](api.md) lists public types, parameters, return values, and errors.

mendi-link is MIT licensed. The [Rust mendi crate](https://docs.rs/crate/mendi/0.0.2) provided the V4 protocol definitions and battery estimate. [mendi-ble-python](https://github.com/BioMycoBit/mendi-ble-python) informed device discovery.
