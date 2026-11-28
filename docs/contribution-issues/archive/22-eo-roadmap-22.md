<!-- eo-toolkit-roadmap:eo-roadmap-22 -->

## Background and motivation

Replaying a known sequence enables reproducible EO application validation when live satellite access is unavailable, including resource-constrained edge experiments.

## Objective

Implement an offline manifest-driven iterator of historical observation events with optional paced delivery.

## Implementation requirements

- **Target:** `src/eo_toolkit/replay/dataset.py; versioned schema documented in docs/replay.md`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
load_replay_manifest(path: PathInput) -> Iterator[ReplayRecord]; replay(records: Iterable[ReplayRecord], *, speed: float | None = None, start: datetime | None = None, end: datetime | None = None, clock: Callable = time.monotonic, sleep: Callable = time.sleep) -> Iterator[ReplayEvent]
```

- Input versioned JSON Lines manifest of local asset paths, unique observation IDs, timezone-aware acquisition timestamps and sensor/provenance metadata; output typed events in deterministic (UTC time, ID) order. Require sorted input and reject order violations rather than loading and sorting the full dataset.
- Resolve relative assets against the manifest directory with explicit containment policy; reject missing files, malformed schema and duplicate IDs under a documented bounded/on-disk validation strategy. Preserve acquisition provenance/geospatial references; read no pixel arrays during event delivery.
- speed=None replays immediately. Positive finite speed scales observation-time deltas, using monotonic clock for elapsed pacing; inject clock/sleep so tests never wait. Filter inclusive start/end in UTC, preserve equal-time ordering and close resources on early termination.
- Use stdlib JSON/dataclasses/datetime; expose an iterator, not callbacks that create an orchestration engine. Bound manifest processing memory; document any per-record header validation and separate recorded acquisition time from actual delivery time.
- **Recommended libraries/dependencies:** Python standard library; existing I/O only for optional header validation.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Replaying the same manifest produces identical record order and acquisition times.
- [ ] Pacing/filter semantics are verified by a fake clock without wall-time delays.
- [ ] Malformed/unsorted/missing-asset inputs fail clearly and no network/runtime is required.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic JSONL manifests and tiny local GeoTIFFs for ordering, filtering, same-time IDs, UTC offsets, missing assets, invalid schema, duplicates and traversal policy.
- Fake-clock tests for immediate and scaled pacing, delayed consumers, monotonic behavior and early stop; no real sleeps. Integration records event order and verifies unchanged file metadata/content without raster reads.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Live acquisition, satellite scheduling, distributed simulation, workflow execution, model inference and downloading historical datasets.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)
- [Python time documentation](https://docs.python.org/3/library/time.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
