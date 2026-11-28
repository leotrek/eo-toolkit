<!-- eo-toolkit-roadmap:eo-roadmap-08 -->

# Implement cloud and cloud-shadow masking

## Background and motivation

Clouds and their shadows can mimic vegetation or burn changes. L2A scene classification provides an interpretable lightweight mask without an ML runtime.

## Objective

Return separate cloud, cloud-shadow and valid-pixel boolean masks with explicit polarity and coverage percentages. Define denominator: valid observed SCL pixels for cloud/shadow coverage, all grid pixels for valid coverage; report no valid observations explicitly.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/preprocessing/cloud_masking/`
- Tests and private synthetic fixtures: `tests/unit/preprocessing/cloud_masking/`
- Executable examples and configuration: `examples/preprocessing/cloud_masking/`
- API and usage documentation: `docs/contributions/preprocessing-cloud_masking.md`
- Optional dependencies: `src/eo_toolkit/preprocessing/cloud_masking/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
scl_masks(scl, *, excluded_classes=(0,1,3,8,9,10)) -> MaskResult; apply_scl_mask(data, metadata, scl, scl_metadata, *, excluded_classes=(0,1,3,8,9,10), align=False) -> MaskedRasterResult
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Return separate cloud, cloud-shadow and valid-pixel boolean masks with explicit polarity and coverage percentages. Define denominator: valid observed SCL pixels for cloud/shadow coverage, all grid pixels for valid coverage; report no valid observations explicitly.
- Support differing SCL/reflectance grids through direct Rasterio nearest-neighbor alignment when explicitly requested; otherwise reject mismatch. Preserve existing invalidity and geographic metadata. Document smoke, snow, bright-surface limitations and configurable exclusions. Additional quality-mask support requires documented bit definitions and its own fixtures.
- Input categorical SCL array/metadata and aligned multispectral arrays, with an example reading GeoTIFFs via io. Mask no-data, saturated/defective, shadow, medium/high cloud and cirrus by default; document the configurable snow/ice and low-probability policies with verified class meanings.
- Return a boolean valid mask (True means usable); applying it yields float32 reflectance with NaN nodata, preserving existing invalidity, CRS, transform, dimensions and descriptions. Do not confuse mask polarity with Rasterio feature masks.
- Use vectorized NumPy membership/boolean operations on caller-sized windows; support tile-wise use with identical results. Explain that SCL is a supplied product, not a newly implemented cloud detector.

Reject fractional/unknown classification codes and missing SCL explicitly. Test every supported class, custom exclusions, coarse-grid nearest alignment, all-cloud/all-invalid inputs and coverage denominator semantics.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Return separate cloud, cloud-shadow and valid-pixel boolean masks with explicit polarity and coverage percentages. Define denominator: valid observed SCL pixels for cloud/shadow coverage, all grid pixels for valid coverage; report no valid observations explicitly.
- [ ] Support differing SCL/reflectance grids through direct Rasterio nearest-neighbor alignment when explicitly requested; otherwise reject mismatch. Preserve existing invalidity and geographic metadata. Document smoke, snow, bright-surface limitations and configurable exclusions. Additional quality-mask support requires documented bit definitions and its own fixtures.
- [ ] Default clouds/shadows and invalid source pixels are excluded with documented polarity.
- [ ] Tile-wise and whole-array application agree and georeferencing is preserved.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Synthetic raster containing every documented SCL class, custom exclusions, preexisting nodata, unknown classes, shape/CRS/transform mismatch and all-cloud windows.
- Offline integration reads tiny aligned reflectance/SCL GeoTIFFs, applies the mask and writes output; demonstrate nearest-neighbor alignment of a coarse SCL using Rasterio directly.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/preprocessing/cloud_masking`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/preprocessing/cloud_masking/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No ML cloud detector, shadow projection, atmospheric correction or acquisition.

## References

- [Copernicus Sentinel-2 L2A bands and scene classification](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html)
- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
