<!-- eo-toolkit-roadmap:eo-roadmap-09 -->

# Implement geospatial raster transformations

## Background and motivation

EO bands often have different pixel sizes. Explicit same-CRS resampling makes their grids usable together without pretending that interpolated pixels add information. Multisensor and regional EO products require well-defined CRS transformations. Delegating numerical warping to GDAL avoids custom projection code and helps control working memory.

## Objective

Deliver resampling, reprojection and reference-grid alignment together using Rasterio/GDAL directly. Accept either an explicit reference grid (CRS, affine, width, height) or target CRS/resolution from which a grid is computed; reject conflicting parameters.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/preprocessing/transformations/`
- Tests and private synthetic fixtures: `tests/unit/preprocessing/transformations/`
- Executable examples and configuration: `examples/preprocessing/transformations/`
- API and usage documentation: `docs/contributions/preprocessing-transformations.md`
- Optional dependencies: `src/eo_toolkit/preprocessing/transformations/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
transform_raster(source, destination, *, target: RasterMetadata | None = None, dst_crs=None, resolution=None, resampling=Resampling.nearest, categorical=False, warp_mem_limit_mb=64) -> RasterMetadata
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Deliver resampling, reprojection and reference-grid alignment together using Rasterio/GDAL directly. Accept either an explicit reference grid (CRS, affine, width, height) or target CRS/resolution from which a grid is computed; reject conflicting parameters.
- Support nearest, bilinear and cubic (plus average where justified), constrain categorical masks to nearest, validate spatial extent/dimensions and update the affine/resolution/bounds. Use bounded-memory warping and preserve validity/nodata, band order and descriptions. No tiling or multisensor imports.
- Support nearest, bilinear, cubic and average using Rasterio/GDAL. Require an explicit method; categorical=True permits nearest only. Preserve integer class dtype for nearest and choose/document float32 for continuous interpolation unless a safe explicit dtype is agreed.
- Propagate source validity into destination nodata, including uncovered pixels; require explicit resolution of sources with internal masks but no numeric nodata. Update output dtype, nodata, bounds and resolution consistently; never use zero as an implicit missing-data value.
- Use rasterio.warp.calculate_default_transform and reproject; source/output are local GeoTIFFs. Accept target grid OR resolution, never conflicting definitions; validate target CRS matches dst_crs and explicit dimensions/transform are usable.
- Preserve band count, order and descriptions. Recompute CRS, transform, extent, resolution and dimensions; define interpolation dtype and destination nodata consistently across this contribution’s resampling and reprojection paths. Missing source CRS must fail, never be guessed.
- Honor source nodata/validity and initialize uncovered pixels as invalid. Document axis-order behavior and limitations near poles/antimeridian, transformation-grid availability and unsupported geometry rather than quietly producing a misleading image.
- Reuse a private bounded GDAL warp helper; expose positive warp memory limit, release datasets on error and refuse accidental overwrites. No whole-raster NumPy buffers or custom projection math.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Deliver resampling, reprojection and reference-grid alignment together using Rasterio/GDAL directly. Accept either an explicit reference grid (CRS, affine, width, height) or target CRS/resolution from which a grid is computed; reject conflicting parameters.
- [ ] Support nearest, bilinear and cubic (plus average where justified), constrain categorical masks to nearest, validate spatial extent/dimensions and update the affine/resolution/bounds. Use bounded-memory warping and preserve validity/nodata, band order and descriptions. No tiling or multisensor imports.
- [ ] Categorical output creates no new class values and invalid pixels remain invalid.
- [ ] Configured memory bound is passed to the warp operation and read behavior is bounded.
- [ ] Output is in the requested CRS/grid and metadata agrees with Rasterio control values.
- [ ] No-data outside source coverage and source band semantics are preserved.
- [ ] Invalid grid requests fail clearly and processing uses the configured memory limit.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Synthetic constant/gradient rasters for up/downsampling, known nearest and average results, categorical integrity and requested dimensions/extents.
- Cover nodata islands, uncovered destination areas, multiple bands, invalid memory limits, missing/mismatched CRS and rotated grids or an explicit tested rejection. Assert no full source NumPy allocation; GeoTIFF round-trip metadata.
- Small geographic/projected fixtures with known control points and destination bounds; same-CRS identity and explicit reference-grid cases.
- Test missing/invalid CRS, conflicting target/resolution, invalid resolution, masked/nodata borders, changed pixel size and multiple bands. Compare values/georeferencing against direct Rasterio reference within documented tolerances; instrument bounded behavior.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/preprocessing/transformations`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/preprocessing/transformations/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No super-resolution, multisensor temporal matching or scientific fusion.

## References

- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)
- [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
