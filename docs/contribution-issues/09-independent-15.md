<!-- eo-toolkit-roadmap:eo-roadmap-15 -->

# Implement multisensor EO data preparation

## Background and motivation

Combining observations requires matching pixel footprints, not merely matching image shape. A reference-grid alignment layer makes this requirement explicit for any sensor. Observations from different satellites rarely share exact acquisition times. Explicit tolerances and deterministic tie-breaking prevent accidental temporal mismatches without loading imagery. A co-registered multi-band product can support downstream wildfire and other EO analyses, but stacking must retain physical units and must not imply scientific sensor fusion.

## Objective

Accept independently supplied optical/thermal local assets and contribution-local Observation records (id, sensor, timezone-aware acquired_at, asset paths and metadata). Identify geographic overlap using transformed bounds and align different CRS/resolutions to caller reference grid using Rasterio directly.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/fusion/multisensor/`
- Tests and private synthetic fixtures: `tests/unit/fusion/multisensor/`
- Executable examples and configuration: `examples/fusion/multisensor/`
- API and usage documentation: `docs/contributions/fusion-multisensor.md`
- Optional dependencies: `src/eo_toolkit/fusion/multisensor/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
match_observations(primary, secondary, *, tolerance: timedelta, allow_reuse=True) -> Iterator[TemporalMatch]; prepare_multisensor(observations, destination, *, reference: RasterMetadata, band_specs, tolerance, resampling, window_size=(512,512)) -> MultisensorResult
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Accept independently supplied optical/thermal local assets and contribution-local Observation records (id, sensor, timezone-aware acquired_at, asset paths and metadata). Identify geographic overlap using transformed bounds and align different CRS/resolutions to caller reference grid using Rasterio directly.
- Deliver temporal matching, spatial alignment and band stacking here. Define nearest-time tie breaks, inclusive matching window, reuse and unmatched policy, deterministic ordering, signed deltas and preservation of original timestamps. Preserve per-band sensor/scale/offset provenance and define intersection/union validity policies. No acquisition, transformations or eo-models imports; no ML fusion.
- Inputs are GeoTIFF paths and explicit reference path/grid; produce one aligned GeoTIFF per source, preserving individual band counts, descriptions, units and acquisition provenance. The alignment helper preserves separate assets before the local stacking stage.
- Output CRS, affine transform, width and height must match the reference within a documented numeric tolerance. Reference metadata supplies spatial grid only, never overwrites source band dtype/count/nodata. Document full-reference extent as the initial coverage policy.
- Require explicit resampling per source; categorical sources use nearest neighbor. Use Rasterio warp operations directly for both same-CRS grid changes and different-CRS reprojection; preserve validity and mark uncovered reference areas as nodata.
- Process sources sequentially with bounded warp memory; reject missing CRS, duplicate destinations and source/output collisions. Define non-overlapping-source behavior (all-invalid output with a diagnostic) and partial-output cleanup policy.
- Accept timestamped metadata records (or adapters for STAC/acquisition manifests), not raster pixels. Normalize aware datetimes to UTC; reject naive timestamps and negative tolerances. Define inclusive tolerance and delta as secondary_time - primary_time.
- Match nearest absolute time; break ties by earlier secondary timestamp then stable observation ID. allow_reuse=False uses a documented deterministic greedy policy, not an implied globally optimal assignment.
- Require inputs sorted by (UTC timestamp, ID), validate monotonic order, and use streaming buffers bounded by active tolerance-window density. Document that dense windows may still require memory proportional to their observations. Preserve source records and asset/geospatial references unchanged.
- Emit one result per primary observation with an explicit unmatched state, without performing discovery or pixel I/O in the matcher. Use standard-library datetime, collections and dataclasses; do not force pandas/xarray dependencies.
- Accept aligned local GeoTIFFs and explicit ordered BandSpecs; output one band-first GeoTIFF plus JSON sidecar mapping each band to source, source band, units, available scale/offset and time. Preserve this extra provenance outside RasterMetadata.
- Require equal CRS, transform, width and height and reject mismatches. Use this contribution’s own direct Rasterio alignment in examples. Do not change temperature/reflectance values or apply radiometric conversion implicitly.
- Choose a common safe output dtype (float32 default) with a documented precision/cast policy; exclude each source nodata/mask and write common NaN nodata for floating output. Reject unsafe requested integer conversions rather than dropping invalidity or precision silently.
- Read/write window-by-window, preserve caller band order and descriptions, validate metadata/units count, and refuse source/output collisions and existing destinations. Acquisition times remain per-band, not falsely one common scene time.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Accept independently supplied optical/thermal local assets and contribution-local Observation records (id, sensor, timezone-aware acquired_at, asset paths and metadata). Identify geographic overlap using transformed bounds and align different CRS/resolutions to caller reference grid using Rasterio directly.
- [ ] Deliver temporal matching, spatial alignment and band stacking here. Define nearest-time tie breaks, inclusive matching window, reuse and unmatched policy, deterministic ordering, signed deltas and preservation of original timestamps. Preserve per-band sensor/scale/offset provenance and define intersection/union validity policies. No acquisition, transformations or eo-models imports; no ML fusion.
- [ ] All output grids match the reference and preserve their own band semantics.
- [ ] Same/different CRS paths use direct Rasterio warps inside this contribution.
- [ ] Coverage and failure policies are documented and tested.
- [ ] All selected matches lie within inclusive tolerance and tie-breaking is reproducible.
- [ ] Unmatched records and reuse policy are explicit and covered by tests.
- [ ] Temporal matching performs no raster reads or network calls and buffers follow the documented window bound.
- [ ] Output ordering, values and per-band source/unit/time mapping match BandSpecs.
- [ ] Only matching grids stack; source invalidity survives common dtype conversion.
- [ ] Windowed output and a reproducible provenance sidecar round-trip successfully.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Synthetic sources with shifted origins, differing resolution/CRS, rotated grids, partial/no overlap and internal nodata; known impulse/coordinate-pattern values.
- Integration verifies exact reference grid for every output, no invented valid pixels, categorical integrity and no whole-raster buffering. Test invalid lists, missing CRS and destination collisions.
- Synthetic records for exact/tolerance-boundary matches, UTC offsets, ties, duplicates, empty streams, no matches and both reuse modes.
- Reject unsorted/naive timestamps and invalid tolerance; verify signed delta, deterministic ties, streaming consumption and preserved asset references. Integrate offline manifest-shaped records from two sensors.
- Synthetic aligned optical and thermal rasters with distinct units, dtypes/nodata, known band values and ordering; verify sidecar schema and unmodified sources.
- Reject shifted/same-size-but-different-grid sources, missing CRS, unsafe casting and invalid BandSpecs. Integrate alignment followed by stacking and verify peak reads are window-bounded.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/fusion/multisensor`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/fusion/multisensor/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No ML fusion, automatic acquisition or scientific fusion beyond preparation.

## References

- [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)
- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)
- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
