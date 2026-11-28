<!-- eo-toolkit-roadmap:eo-roadmap-22 -->

# Implement historical EO data replay

## Background and motivation

Replaying a known sequence enables reproducible EO application validation when live satellite access is unavailable, including resource-constrained edge experiments.

## Objective

Support versioned CSV and JSON manifests (JSON Lines optional; YAML optional only with a local dependency). ReplayRecord owns id, timezone-aware acquisition timestamp, sensor, asset paths and provenance. Sort unsorted input deterministically by (UTC timestamp,id) using a documented bounded/on-disk strategy; never read all raster pixels.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/replay/historical/`
- Tests and private synthetic fixtures: `tests/unit/replay/historical/`
- Executable examples and configuration: `examples/replay/historical/`
- API and usage documentation: `docs/contributions/replay-historical.md`
- Optional dependencies: `src/eo_toolkit/replay/historical/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
load_replay_manifest(path, *, format=None) -> Iterator[ReplayRecord]; replay(records, *, mode="step", speed=1.0, delay=None, start=None, end=None, clock=time.monotonic, sleep=time.sleep, cancelled=None) -> Iterator[ReplayEvent]
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Support versioned CSV and JSON manifests (JSON Lines optional; YAML optional only with a local dependency). ReplayRecord owns id, timezone-aware acquisition timestamp, sensor, asset paths and provenance. Sort unsorted input deterministically by (UTC timestamp,id) using a documented bounded/on-disk strategy; never read all raster pixels.
- Provide deterministic step mode, real-time speed=1, accelerated positive speed and explicit configurable inter-observation delay policy. Inject clock/sleep and cancellation, distinguish original acquisition time from replay delivery time, handle late consumers and clean interruption. Preserve source times and document missing/invalid file policy. No acquisition, scheduler or network simulation dependencies.
- Resolve relative assets against the manifest directory with explicit containment policy; reject missing files, malformed schema and duplicate IDs under a documented bounded/on-disk validation strategy. Preserve acquisition provenance/geospatial references; read no pixel arrays during event delivery.
- speed=None replays immediately. Positive finite speed scales observation-time deltas, using monotonic clock for elapsed pacing; inject clock/sleep so tests never wait. Filter inclusive start/end in UTC, preserve equal-time ordering and close resources on early termination.
- Use stdlib JSON/dataclasses/datetime; expose an iterator, not callbacks that create an orchestration engine. Bound manifest processing memory; document any per-record header validation and separate recorded acquisition time from actual delivery time.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Support versioned CSV and JSON manifests (JSON Lines optional; YAML optional only with a local dependency). ReplayRecord owns id, timezone-aware acquisition timestamp, sensor, asset paths and provenance. Sort unsorted input deterministically by (UTC timestamp,id) using a documented bounded/on-disk strategy; never read all raster pixels.
- [ ] Provide deterministic step mode, real-time speed=1, accelerated positive speed and explicit configurable inter-observation delay policy. Inject clock/sleep and cancellation, distinguish original acquisition time from replay delivery time, handle late consumers and clean interruption. Preserve source times and document missing/invalid file policy. No acquisition, scheduler or network simulation dependencies.
- [ ] Replaying the same manifest produces identical record order and acquisition times.
- [ ] Pacing/filter semantics are verified by a fake clock without wall-time delays.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Synthetic JSONL manifests and tiny local GeoTIFFs for ordering, filtering, same-time IDs, UTC offsets, missing assets, invalid schema, duplicates and traversal policy.
- Fake-clock tests for immediate and scaled pacing, delayed consumers, monotonic behavior and early stop; no real sleeps. Integration records event order and verifies unchanged file metadata/content without raster reads.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/replay/historical`.

## Documentation requirements

Document clean-environment installation, optional dependency licensing/platform costs, complete public API and local record schemas, execution examples, expected inputs/outputs, memory/disk costs, failure policies, supported providers/product levels where relevant, and scientific/measurement limitations. Include a tiny offline synthetic example; live acquisition examples are opt-in and use environment credentials. Update only the assigned documentation page for routine work.

## Expected deliverables

- Complete reusable implementation and typed contribution-local contracts.
- Local dependency files when needed, with rationale and install instructions.
- Independent unit tests, synthetic fixtures and mocked-service tests.
- Executable examples and configuration in the assigned directory.
- API/usage documentation, limitations and source attribution.

## Independence requirements

- Must not depend on another open GitHub issue, eo-models, eo-workflows, any other LeoTrek repository or proprietary service.
- Must be independently installable, executable and testable against the current foundation and established third-party libraries.
- Must primarily modify its assigned implementation, test, example and documentation directories.
- Use direct Rasterio/NumPy/PySTAC operations; small private adapter and fixture duplication is acceptable.
- Keep optional dependencies in the assigned requirements files. Base installation and importing unrelated modules must work without them. No shared CLI, registry, parent initialization, global fixtures, workflows or pyproject changes are needed.
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/replay/historical/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No live acquisition, workflow engine or satellite/network simulation.

## References

- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)
- [Python time documentation](https://docs.python.org/3/library/time.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
