<!-- eo-toolkit-roadmap:eo-roadmap-06 -->

# Implement multispectral image preprocessing

## Background and motivation

Applications need an explicit, reproducible band order. The I/O layer already reads numbered bands; a small semantic wrapper can add named selection without duplicating raster reads. Numerically comparable rasters support downstream EO methods, but invalid pixels and per-band physical scales must not be lost. Bounded processing matters more than global in-memory convenience.

## Objective

Accept arrays plus metadata and local raster inputs; provide explicit named/indexed band selection and caller ordering, per-band min-max and mean/std normalization, radiometric scale and additive offset, and optional clipping. Define calibration then normalization then clipping order. Preserve descriptions and record original per-band units, scales and parameters in a local JSON-compatible provenance object.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/preprocessing/multispectral/`
- Tests and private synthetic fixtures: `tests/unit/preprocessing/multispectral/`
- Executable examples and configuration: `examples/preprocessing/multispectral/`
- API and usage documentation: `docs/contributions/preprocessing-multispectral.md`
- Optional dependencies: `src/eo_toolkit/preprocessing/multispectral/requirements.txt` and development-only `requirements-test.txt` when needed.

## First contribution entry point

This issue welcomes first-time contributors with basic Python/NumPy knowledge.
The `beginner` label identifies the guided starting steps below; `intermediate`
describes the complete capability. Work through these steps in the same issue
and assigned directories; no separate issue or contribution is a prerequisite.

Start with explicit numeric band selection for a tiny three-band NumPy array, then add caller-defined ordering and hand-computed tests. Next add named-band validation, array normalization and nodata cases before the bounded-memory raster wrapper.

The full acceptance criteria still apply. A focused draft PR can start with the
array API and tests, with remaining work tracked in this issue. This is not
a promise of maintainer mentorship or a `good first issue` classification.

## Technical requirements

### Proposed public Python API

```python
select_bands(data, metadata, bands, *, band_map=None) -> tuple[NDArray, RasterMetadata]; preprocess_array(data, metadata, *, bands=None, scale=None, offset=None, method=None, statistics=None, clip=None) -> PreprocessingResult; preprocess_raster(source, destination, *, window_size=(512,512), **options) -> PreprocessingResult
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Accept arrays plus metadata and local raster inputs; provide explicit named/indexed band selection and caller ordering, per-band min-max and mean/std normalization, radiometric scale and additive offset, and optional clipping. Define calibration then normalization then clipping order. Preserve descriptions and record original per-band units, scales and parameters in a local JSON-compatible provenance object.
- Validate missing/incompatible bands, statistics lengths, finite scales/offsets and clipping ranges. Promote before arithmetic, exclude nodata/invalid samples, and document output float dtype/ranges. Raster processing uses local window iteration and stable streaming statistics; it must not import the tiling or acquisition modules.
- Accept local GeoTIFF, nonempty requested band order, optional caller-provided name-to-1-based-index map and optional integer Window; return the existing (array, metadata) contract.
- Resolve names only from an explicit map or unambiguous nonempty source descriptions; reject missing/ambiguous names, mixed conflicting maps, invalid indices and duplicate requested bands with clear errors. Do not infer a satellite from filenames.
- Delegate pixel reads to io.read_geotiff(bands=..., window=...). Preserve selected descriptions, dtype, nodata, CRS and window transform; output count follows selection.
- Read only selected bands/window and avoid extra copies or full-image reads. Document that caller band maps are trusted semantic input, not automatic physical wavelength discovery.
- Accept band-first numeric arrays and matching metadata, or local GeoTIFF paths. Return float32 normalized data with NaN nodata, unchanged grid and descriptions indicating normalization; keep method, original units and statistics in a separate JSON-serializable provenance record.
- Min-max is (x-min)/(max-min); z-score is (x-mean)/std with population standard deviation. Use per-band valid pixels, excluding nodata, masks, NaN and infinity. Document constant-band output zero for valid pixels and an explicit all-invalid band error.
- Allow caller-supplied per-band statistics for comparable scenes; do not silently clip values outside the fitted min/max. Separate numerical normalization from sensor radiometric scale/offset calibration.
- File processing uses bounded windows and a stable streaming statistics pass followed by a writing pass, with float64 accumulators. Do not concatenate tiles or call read() without a window. Preserve source grid and refuse accidental output overwrite.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Accept arrays plus metadata and local raster inputs; provide explicit named/indexed band selection and caller ordering, per-band min-max and mean/std normalization, radiometric scale and additive offset, and optional clipping. Define calibration then normalization then clipping order. Preserve descriptions and record original per-band units, scales and parameters in a local JSON-compatible provenance object.
- [ ] Validate missing/incompatible bands, statistics lengths, finite scales/offsets and clipping ranges. Promote before arithmetic, exclude nodata/invalid samples, and document output float dtype/ranges. Raster processing uses local window iteration and stable streaming statistics; it must not import the tiling or acquisition modules.
- [ ] Requested bands appear in exact caller order with matching metadata.
- [ ] Named selection rejects ambiguity and reuses existing selected-band I/O.
- [ ] No acquisition or sensor-specific dependencies are introduced.
- [ ] Both methods match hand-computed valid-pixel values and exclude invalid samples.
- [ ] Windowed results agree with array results without whole-raster allocation.
- [ ] Statistics/provenance serialize to JSON and support reuse on another scene.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Synthetic raster with known pixel values/descriptions; test numeric, named and mixed order, explicit mapping, absent/duplicate descriptions, duplicates and unknown names.
- Verify selected window metadata and exact arrays, invalid map values and unchanged source file. Integration test passes selected result to write_geotiff.
- Known arrays for both formulas, integer promotion, per-band statistics, constant/all-invalid bands, finite/NaN nodata and extreme values.
- Compare full-array and multiple-window file outputs/statistics within documented tolerance; supplied statistics must yield consistent output across scene partitions. Verify metadata and bounded read sizes.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/preprocessing/multispectral`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/preprocessing/multispectral/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No acquisition, resampling, spectral indices, histogram equalization or atmospheric correction.

## References

- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)
- [NumPy divide and conditional output](https://numpy.org/doc/stable/reference/generated/numpy.divide.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
