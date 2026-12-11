---
title: Architecture & codebase tour
description: Trace how mendi-link decouples BLE notifications, decodes Protocol Buffers, estimates hemoglobin, and validates documentation.
sidebar_position: 12
---

# Architecture & codebase tour

`mendi-link` is intentionally compact (~250 lines of handwritten runtime Python plus generated Protocol Buffers bindings) with zero background threads and strict lifetime management. This tour walks through how the modules fit together, why key concurrency choices were made, and how to test changes locally.

---

## Repository map

| Path | Responsibility |
| --- | --- |
| [`src/mendi_link/__init__.py`](source://src/mendi_link/__init__.py) | Public package exports (`__all__`). |
| [`src/mendi_link/client.py`](source://src/mendi_link/client.py) | BLE scanning (`discover`), session lifecycle (`connect`, `Mendi`), `Battery` decoding, and bounded `frames()` and `timed_frames()` streams. |
| [`src/mendi_link/hemoglobin.py`](source://src/mendi_link/hemoglobin.py) | Immutable `HemoglobinCalibration` and `HemoglobinChange` dataclasses implementing Modified Beer–Lambert estimation. |
| [`protocol/mendi_v4.proto`](source://protocol/mendi_v4.proto) | Canonical Protocol Buffers v3 schema (`Frame` and `Adc`), compiled into `mendi_v4_pb2.py` and `mendi_v4_pb2.pyi`. |
| [`docs/examples/stream_hemoglobin.py`](source://docs/examples/stream_hemoglobin.py) | Standalone CLI reference tool supporting `--demo` and live TOML-calibrated CSV streaming. |
| [`tests/test_client.py`](source://tests/test_client.py) | Hardware wire-payload unit tests and mocked `IsolatedAsyncioTestCase` stream/overflow/cleanup tests. |
| [`tests/test_hemoglobin.py`](source://tests/test_hemoglobin.py) | Forward-model recovery, zero-baseline identity, and invalid-input rejection tests. |
| [`scripts/check_docs.py`](source://scripts/check_docs.py) | MkDocs build hook validating frontmatter, compiling every Python snippet, and resolving `source://` AST links. |

---

## Follow a frame across three boundaries

```mermaid
flowchart LR
    BLE["ABB1 callback"] --> Q["Bounded queue<br/>receipt time, sequence, bytes"]
    Q --> D["Decode Frame"]
    D --> T["timed_frames() · TimedFrame"]
    T --> F["frames() · Frame only"]
    F --> H["estimate() with baseline"]
```

### 1. Bluetooth callback to bounded queue (`client.py`)

[`Mendi.timed_frames()`](source://src/mendi_link/client.py#Mendi.timed_frames) owns the BLE subscription. Each callback reads `perf_counter_ns()`, assigns a one-based sequence number and copies the payload into the queue. A full queue evicts the oldest entry and increments the drop counter. The consumer decodes the bytes and attaches the current drop count. `frames()` uses the same iterator and yields only the decoded message.

Active capture registers cleanup before sending the start command because a write can take effect even if its response times out. On exit, the client marks the stream closed and wakes a waiting consumer with a `None` sentinel if the queue is empty. While connected it requests sensor stop before removing notifications in reverse order. Finally it releases any Windows throughput preference and clears the subscription guard.

### 2. Wire bytes to typed `Frame` (`mendi_v4.proto`)

`Frame.FromString(payload)` turns raw bytes into a typed `Frame` object. Generated Python bindings (`mendi_v4_pb2.py`) and type stubs (`mendi_v4_pb2.pyi`) are committed and packaged into the wheel so users never need a `protoc` compiler at install time.

### 3. Stateless `Frame` pair to `HemoglobinChange` (`hemoglobin.py`)

[`HemoglobinCalibration`](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration) is a frozen, `slots=True`, keyword-only dataclass. Rather than storing a hidden baseline inside `Mendi`, `estimate(frame, *, baseline, channel="left")` takes both frames explicitly—making offline replay, rolling baselines, and multi-channel estimation trivial and bug-free.

---

## Contributing & local verification

### Run tests and build distributions

```sh
uv sync --extra docs
uv run python -m unittest discover -s tests -v
uv run python docs/examples/stream_hemoglobin.py --demo
uv build
uvx twine check --strict dist/*
```

### Regenerate Protocol Buffers bindings

If you modify [`protocol/mendi_v4.proto`](source://protocol/mendi_v4.proto), regenerate both the runtime module and `.pyi` type stub with `grpcio-tools`:

```sh
uvx --from grpcio-tools==1.73.1 python -m grpc_tools.protoc \
  -Imendi_link=protocol \
  --python_out=src \
  --pyi_out=src \
  mendi_link/mendi_v4.proto
```

### Build and preview documentation

```sh
uv run --extra docs mkdocs build --strict
uv run --extra docs mkdocs serve
```

During every build, [`scripts/check_docs.py`](source://scripts/check_docs.py) runs automatically as an MkDocs hook and enforces four quality checks:

1. Every page has non-empty `title` and `description` strings plus a positive integer `sidebar_position` in YAML frontmatter.
2. Every fenced code block declares an explicit language tag.
3. Every `python` fenced code block compiles without `SyntaxError` via `compile(..., "exec")`.
4. Every `source://path/to/file.py#Symbol.method` link resolves against the real file and Python AST in the repository, rewriting to a line-anchored GitHub URL (`main` during development, or the exact `vX.Y.Z` tag during release builds).
