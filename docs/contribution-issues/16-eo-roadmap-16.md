<!-- eo-toolkit-roadmap:eo-roadmap-16 -->

## Background and motivation

Observations from different satellites rarely share exact acquisition times. Explicit tolerances and deterministic tie-breaking prevent accidental temporal mismatches without loading imagery.

## Objective

Add metadata-only nearest-time matching for timezone-aware observations.

## Implementation requirements

- **Target:** `src/eo_toolkit/fusion/temporal.py; small typed records in that module`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
match_observations(primary: Iterable[Observation], secondary: Iterable[Observation], *, tolerance: timedelta, allow_reuse: bool = True) -> Iterator[TemporalMatch]; Observation has id, acquired_at and asset references; TemporalMatch includes both observations and signed time_delta
```

- Accept timestamped metadata records (or adapters for STAC/acquisition manifests), not raster pixels. Normalize aware datetimes to UTC; reject naive timestamps and negative tolerances. Define inclusive tolerance and delta as secondary_time - primary_time.
- Match nearest absolute time; break ties by earlier secondary timestamp then stable observation ID. allow_reuse=False uses a documented deterministic greedy policy, not an implied globally optimal assignment.
- Require inputs sorted by (UTC timestamp, ID), validate monotonic order, and use streaming buffers bounded by active tolerance-window density. Document that dense windows may still require memory proportional to their observations. Preserve source records and asset/geospatial references unchanged.
- Emit one result per primary observation with an explicit unmatched state, without performing discovery or I/O. Use standard-library datetime, collections and dataclasses; do not force pandas/xarray dependencies.
- **Recommended libraries/dependencies:** Python standard library only; no new runtime dependencies.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] All selected matches lie within inclusive tolerance and tie-breaking is reproducible.
- [ ] Unmatched records and reuse policy are explicit and covered by tests.
- [ ] No raster reads or network calls occur and buffers follow the documented window bound.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic records for exact/tolerance-boundary matches, UTC offsets, ties, duplicates, empty streams, no matches and both reuse modes.
- Reject unsorted/naive timestamps and invalid tolerance; verify signed delta, deterministic ties, streaming consumption and preserved asset references. Integrate offline manifest-shaped records from two sensors.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Spatiotemporal database, interpolation, global assignment optimization, catalog queries and scheduler/runtime integration.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
