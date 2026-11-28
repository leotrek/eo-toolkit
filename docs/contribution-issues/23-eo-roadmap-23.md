<!-- eo-toolkit-roadmap:eo-roadmap-23 -->

## Background and motivation

Repeatable time and memory measurements help contributors assess tradeoffs on AMD64/ARM64 and constrained devices without relying on private datasets or hardware.

## Objective

Add an opt-in offline benchmark harness for the current raster foundation and later processing operations, with reproducible machine-readable reports.

## Implementation requirements

- **Target:** `benchmarks/run.py, benchmarks/__init__.py and benchmarks/scenarios.py; docs/benchmarks.md; test harness behavior in tests/integration/test_benchmarks.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
python -m benchmarks.run --scenario io --width 1024 --height 1024 --bands 4 --window-size 256 --repeats 3 --output report.json; run_benchmark(config: BenchmarkConfig) -> BenchmarkReport
```

- Generate deterministic synthetic GeoTIFFs using fixed seeds, documented dtype/nodata/CRS/transform and a configurable temporary work directory. Baseline scenarios: header inspection, full/selected-band reads, window iteration and write/read round trip; future algorithms register scenarios only when implemented.
- Report schema version, scenario/parameters, correctness/checksum verification, warmup and repeat counts, per-run wall duration via perf_counter, medians, throughput units, Python/library/GDAL versions, OS and architecture. Never record credentials or machine-identifying hostnames by default.
- Measure process peak RSS with a documented cross-platform method and units; use isolated worker processes per trial to avoid cumulative high-water marks. Report unavailable metrics explicitly. tracemalloc alone does not measure NumPy/GDAL native memory; optional psutil or resource adapters must state sampling/peak limitations.
- No absolute timing pass/fail thresholds in normal CI and no fixed hardware assumptions. Keep default data small, bound configurable sizes and cleanup temporary assets. Add an opt-in manual CI workflow only if it runs offline synthetic scenarios and uploads artifacts without publication.
- **Recommended libraries/dependencies:** Standard library plus existing NumPy/Rasterio; optional psutil in a benchmark extra if justified for portable RSS reporting.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Tiny offline benchmark runs produce reproducible metadata/checksums and valid JSON reports.
- [ ] Timing and RSS methodology/units/limitations are explicit and tests avoid speed thresholds.
- [ ] Harness works without GPU, credentials, satellite data or mandatory new runtime dependencies.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Unit-test configuration/schema validation, deterministic generation, aggregation/units, cleanup on failure and unavailable-memory reporting; mocked clocks/metrics avoid unstable performance assertions.
- Offline integration runs tiny CLI benchmark and parses strict JSON, verifies output correctness and isolated trial behavior. Demonstrate an explicit larger local run in docs, not the default test suite.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Performance claims for untested devices, implementing new EO algorithms, distributed benchmark infrastructure, ML benchmarks and CI timing gates.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Python time documentation](https://docs.python.org/3/library/time.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
