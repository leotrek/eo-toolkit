<!-- eo-toolkit-roadmap:eo-roadmap-23 -->

# Implement EO processing performance benchmarking

## Background and motivation

Repeatable time and memory measurements help contributors assess tradeoffs on AMD64/ARM64 and constrained devices without relying on private datasets or hardware.

## Objective

Use only existing NumPy/Rasterio workloads initially: raster reads/writes, window operations and representative numerical band arithmetic. Generate synthetic raster data in bounded windows with configurable dimensions, spectral count, tile sizes and seed.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `benchmarks/eo_processing/`
- Tests and private synthetic fixtures: `tests/unit/benchmarks/eo_processing/`
- Executable examples and configuration: `examples/benchmarks/eo_processing/`
- API and usage documentation: `docs/contributions/eo-processing.md`
- Optional dependencies: `benchmarks/eo_processing/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
python -m benchmarks.eo_processing.run --scenario io --width 1024 --height 1024 --bands 4 --tile-size 256 --warmup 1 --repeats 3 --output report.json; run_benchmark(config: BenchmarkConfig) -> BenchmarkReport
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Use only existing NumPy/Rasterio workloads initially: raster reads/writes, window operations and representative numerical band arithmetic. Generate synthetic raster data in bounded windows with configurable dimensions, spectral count, tile sizes and seed.
- Measure latency, throughput with units, peak process memory including native allocations, CPU utilization where supported, input/output byte sizes and software/hardware configuration. Isolate trials; report unavailable metrics as null with reasons. Record warm-up/repeat counts, raw trials, aggregation, cache and sampling methodology. Target Raspberry Pi, NVIDIA Jetson, AMD64 and compatible ARM64 without requiring these devices in tests or inventing measurements.
- Report schema version, scenario/parameters, correctness/checksum verification, warmup and repeat counts, per-run wall duration via perf_counter, medians, throughput units, Python/library/GDAL versions, OS and architecture. Never record credentials or machine-identifying hostnames by default.
- Measure process peak RSS with a documented cross-platform method and units; use isolated worker processes per trial to avoid cumulative high-water marks. Report unavailable metrics explicitly. tracemalloc alone does not measure NumPy/GDAL native memory; optional psutil or resource adapters must state sampling/peak limitations.
- No absolute timing pass/fail thresholds in normal CI and no fixed hardware assumptions. Keep default data small, bound configurable sizes and cleanup temporary assets. Add an opt-in manual CI workflow only if it runs offline synthetic scenarios and uploads artifacts without publication.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and standard library; psutil may be isolated in local requirements for portable process metrics. Benchmark modules are runnable from a checkout using python -m; they are not included in the core wheel.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Use only existing NumPy/Rasterio workloads initially: raster reads/writes, window operations and representative numerical band arithmetic. Generate synthetic raster data in bounded windows with configurable dimensions, spectral count, tile sizes and seed.
- [ ] Measure latency, throughput with units, peak process memory including native allocations, CPU utilization where supported, input/output byte sizes and software/hardware configuration. Isolate trials; report unavailable metrics as null with reasons. Record warm-up/repeat counts, raw trials, aggregation, cache and sampling methodology. Target Raspberry Pi, NVIDIA Jetson, AMD64 and compatible ARM64 without requiring these devices in tests or inventing measurements.
- [ ] Tiny offline benchmark runs produce reproducible metadata/checksums and valid JSON reports.
- [ ] Timing and RSS methodology/units/limitations are explicit and tests avoid speed thresholds.
- [ ] Harness works without GPU, credentials, satellite data or mandatory new runtime dependencies.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Unit-test configuration/schema validation, deterministic generation, aggregation/units, cleanup on failure and unavailable-memory reporting; mocked clocks/metrics avoid unstable performance assertions.
- Offline integration runs tiny CLI benchmark and parses strict JSON, verifies output correctness and isolated trial behavior. Demonstrate an explicit larger local run in docs, not the default test suite.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/benchmarks/eo_processing`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r benchmarks/eo_processing/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No performance claims for untested hardware, ML benchmarks or CI timing gates.

## References

- [Python time documentation](https://docs.python.org/3/library/time.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
