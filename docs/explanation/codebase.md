---
title: Follow a frame through the code
description: Locate the transport, schema, estimator, and terminal example.
sidebar_position: 9
---

# Follow a frame through the code

A frame crosses three boundaries on its way to a CSV row. Each boundary provides a place to investigate an unexpected reading.

1. **Bluetooth to bytes.** The [session implementation](source://src/mendi_link/client.py#Mendi.frames) registers an ABB1 callback. It copies incoming bytes to a bounded queue so application processing can proceed separately from the callback. A slow reader can lose older pending frames.
2. **Bytes to fields.** The iterator decodes each payload using the generated protobuf `Frame` class. The [V4 schema](source://protocol/mendi_v4.proto) defines the sensor fields. Applications can construct the same frame type directly for offline work.
3. **Fields to changes.** The [estimator](source://src/mendi_link/hemoglobin.py#HemoglobinCalibration.estimate) takes both frames as arguments. The caller owns baseline selection. The [terminal example](../examples/stream_hemoglobin.py) picks the first usable frame, retains it, and prints subsequent changes.

## Check a documentation change

From the repository root, install the documentation extra and run the same strict build used in CI.

```sh
python -m pip install -e ".[docs]"
python docs/examples/stream_hemoglobin.py --demo
python -m mkdocs build --strict
python -m mkdocs serve
```

Open the local address printed by MkDocs. Navigation lives in [mkdocs.yml](source://mkdocs.yml). The [build hook](source://scripts/check_docs.py) validates page metadata, compiles Python snippets, and resolves source links to repository files or definitions.
