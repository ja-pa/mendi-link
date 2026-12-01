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
| [`src/mendi_link/client.py`](source://src/mendi_link/client.py) | BLE scanning (`discover`), session lifecycle (`connect`, `Mendi`), `Battery` decoding, and bounded `frames()` streaming. |
| [`src/mendi_link/hemoglobin.py`](source://src/mendi_link/hemoglobin.py) | Immutable `HemoglobinCalibration` and `HemoglobinChange` dataclasses implementing Modified Beer–Lambert estimation. |
| [`protocol/mendi_v4.proto`](source://protocol/mendi_v4.proto) | Canonical Protocol Buffers v3 schema (`Frame` and `Adc`), compiled into `mendi_v4_pb2.py` and `mendi_v4_pb2.pyi`. |
| [`docs/examples/stream_hemoglobin.py`](source://docs/examples/stream_hemoglobin.py) | Standalone CLI reference tool supporting `--demo` and live TOML-calibrated CSV streaming. |
| [`tests/test_client.py`](source://tests/test_client.py) | Hardware wire-payload unit tests and mocked `IsolatedAsyncioTestCase` stream/overflow/cleanup tests. |
| [`tests/test_hemoglobin.py`](source://tests/test_hemoglobin.py) | Forward-model recovery, zero-baseline identity, and invalid-input rejection tests. |
| [`scripts/check_docs.py`](source://scripts/check_docs.py) | MkDocs build hook validating frontmatter, compiling every Python snippet, and resolving `source://` AST links. |

---

## Follow a frame across three boundaries

Every sensor reading crosses three clean architectural boundaries on its way from Bluetooth hardware to a $\Delta\text{HbO}_2$ / $\Delta\text{HbR}$ row. Because the layers share no hidden mutable state, you can test or replace any layer independently.

```mermaid
flowchart TD
    subgraph B1["Boundary 1 · BLE Transport (client.py)"]
        CB["Bleak GATT Callback<br/>receive(_sender, bytearray)"]
        Q["Bounded asyncio.Queue(capacity=128)<br/>bytes | Exception | None<br/>(drop-oldest when full)"]
        REQ["Optional Background Task<br/>request_frames() toggles ABB5"]
        CB -- "enqueue(bytes)" --> Q
        REQ -. "enqueue(exc) on GATT error" .-> Q
    end

    subgraph B2["Boundary 2 · Wire Schema (mendi_v4_pb2.py)"]
        IT["iterate() Async Generator<br/>1 s poll + connection check"]
        PB["Frame.FromString(payload)<br/>Typed 16-field Protobuf Message"]
        Q --> IT --> PB
    end

    subgraph B3["Boundary 3 · Pure Domain Logic (hemoglobin.py & caller)"]
        APP["Caller / stream_hemoglobin.py<br/>Owns baseline & channel choice"]
        EST["HemoglobinCalibration.estimate()<br/>Stateless math → HemoglobinChange"]
        PB --> APP --> EST
    end
```

### 1. Bluetooth callback to bounded queue (`client.py`)

In [`Mendi.frames()`](source://src/mendi_link/client.py#Mendi.frames), Bleak invokes `receive()` whenever an `ABB1` notification arrives:

- **Lazy decoding on the consumer side:** `receive()` copies `bytes(data)` into `queue` without running protobuf parsing inside the BLE callback, keeping callback latency minimal.
- **Drop-oldest ring buffer:** If `queue.full()` is true, `enqueue()` evicts one item via `queue.get_nowait()` before inserting the newest payload. A slow UI or logger therefore drops stale history rather than stalling BLE dispatch or growing memory without bound.
- **Unified wakeup channel (`bytes | Exception | None`):** The queue carries three union types:
    - `bytes`: A raw `ABB1` payload to decode and `yield`.
    - `Exception`: Any GATT error raised inside the background `request_frames()` task while still connected, re-raised directly at the `async for` consumer!
    - `None`: A shutdown sentinel pushed on context exit so a consumer blocked in `await queue.get()` wakes immediately instead of waiting for the 1-second poll timeout.
- **Strict reverse-order teardown:** Nested `try ... finally` blocks guarantee that on break, exception, or cancellation:
    1. `closed` and `frame_received` events are set and `None` is enqueued.
    2. `requester` (`ABB5` loop, which itself unsubscribes `ABB5` in its inner `finally`) is awaited to completion.
    3. `ABB4` notifications are stopped (if subscribed).
    4. `ABB1` notifications are stopped, and `self._streaming` resets to `False`.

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
