<!-- eo-toolkit-roadmap:eo-roadmap-11 -->

# Implement spectral indices for EO imagery

## Background and motivation

Normalized Difference Vegetation Index (NDVI) provides a compact EO feature that can be calculated on individual windows using only NumPy. Explicit validity handling is essential for reliable downstream interpretation. Normalized Burn Ratio (NBR) provides a compact EO feature that can be calculated on individual windows using only NumPy. Explicit validity handling is essential for reliable downstream interpretation. Comparing pre- and post-fire NBR can quantify spectral change. Correct sign, timing and identical grids are necessary before any ecological interpretation. NDMI provides a vegetation moisture-related spectral feature useful across vegetation and wildfire workflows. A window-sized kernel keeps this feature accessible on small devices.

## Objective

Implement all four indices together: NDVI=(NIR-red)/(NIR+red), NBR=(NIR-SWIR2)/(NIR+SWIR2), NDMI=(NIR-SWIR1)/(NIR+SWIR1), dNBR=NBR_before-NBR_after. Accept supplied reflectance arrays or mapped GeoTIFF bands; do not infer sensor bands. dNBR array inputs are precomputed NBR; raster inputs are explicitly documented single-band NBR maps.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/spectral/indices/`
- Tests and private synthetic fixtures: `tests/unit/spectral/indices/`
- Executable examples and configuration: `examples/spectral/indices/`
- API and usage documentation: `docs/contributions/spectral-indices.md`
- Optional dependencies: `src/eo_toolkit/spectral/indices/requirements.txt` and development-only `requirements-test.txt` when needed.

## First contribution entry point

This issue welcomes first-time contributors with basic Python/NumPy knowledge.
The `beginner` label identifies the guided starting steps below; `intermediate`
describes the complete capability. Work through these steps in the same issue
and assigned directories; no separate issue or contribution is a prerequisite.

Start with the NDVI NumPy kernel and hand-computed tests for positive, zero and negative ratios. Next cover division by zero, nodata and integer promotion; reuse the local helper for NBR/NDMI, then add dNBR and windowed raster wrappers.

The full acceptance criteria still apply. A focused draft PR can start with the
array API and tests, with remaining work tracked in this issue. This is not
a promise of maintainer mentorship or a `good first issue` classification.

## Technical requirements

### Proposed public Python API

```python
ndvi(nir, red, *, valid_mask=None) -> NDArray; nbr(nir, swir2, *, valid_mask=None) -> NDArray; ndmi(nir, swir1, *, valid_mask=None) -> NDArray; dnbr(pre_nbr, post_nbr, *, valid_mask=None) -> NDArray; index_raster(source, destination, *, index, bands, window_size=(512,512)) -> RasterMetadata; dnbr_raster(pre_path, post_path, destination, *, pre_time, post_time, window_size=(512,512)) -> RasterMetadata
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Implement all four indices together: NDVI=(NIR-red)/(NIR+red), NBR=(NIR-SWIR2)/(NIR+SWIR2), NDMI=(NIR-SWIR1)/(NIR+SWIR1), dNBR=NBR_before-NBR_after. Accept supplied reflectance arrays or mapped GeoTIFF bands; do not infer sensor bands. dNBR array inputs are precomputed NBR; raster inputs are explicitly documented single-band NBR maps.
- Promote integers before addition/subtraction, initialize invalid output to NaN and exclude zero denominator/nodata/nonfinite values. Require matching CRS, affine, extent and dimensions for raster comparisons; reject mismatches with actionable guidance to Rasterio directly. No alignment contribution is required. Distinguish burn severity/change assessment from active-fire detection; document calibration, seasonality and interpretation limits.
- Calculate `(nir - red) / (nir + red)` on identically shaped, pre-calibrated reflectance arrays; cast before subtraction/addition to avoid integer overflow. Explicitly distinguish red from NIR; document example Landsat 8/9 and Sentinel-2 band mappings without hardcoding them into numerical code.
- Use float32 output with NaN nodata for masked, non-finite inputs and zero denominators. Explicit boolean valid_mask has True=valid; array callers must encode finite nodata into this mask. Do not blindly clip ratios to [-1, 1] or assume negative calibrated reflectance is impossible.
- File wrapper selects two 1-based bands from one co-registered GeoTIFF, excludes finite/NaN nodata and Rasterio invalid masks, and processes integer windows. Output one float32 GeoTIFF band with source CRS/grid and an index description; refuse missing CRS or output overwrite.
- Input arrays must already have physically correct reflectance scale AND additive offset applied; this issue does not infer calibration from filenames or normalize raw DNs. Implement a small private normalized-difference helper in this directory for all included indices.
- Calculate `(nir - swir2) / (nir + swir2)` on identically shaped, pre-calibrated reflectance arrays; cast before subtraction/addition to avoid integer overflow. Use SWIR2, not SWIR1; document example sensor band mappings and that an index alone is not a burn-severity classification.
- Accept unscaled floating NBR arrays or two single-band GeoTIFF NBR products; require identical shapes and, for files, equivalent CRS, transform and dimensions using a documented strict tolerance. Reject mismatches instead of warping implicitly.
- Output float32 `pre_nbr - post_nbr`, NaN wherever either observation is invalid; promote before subtraction, do not clip and do not silently multiply by 1000. Document sign and any source NBR scale conversion callers must perform.
- Require timezone-aware pre_time < post_time for file processing; keep timestamps and source identity in a documented sidecar/provenance return, not extra fields silently added to RasterMetadata.
- Read paired windows and write one output band with preserved grid, NaN nodata and dNBR description; preserve no stale NBR band label. Use the NBR API for examples, without reimplementing it.
- Compute `(nir - swir1) / (nir + swir1)` after float promotion on equal-shaped arrays. Explicitly use SWIR1, distinguishing this from NBR SWIR2 and green/NIR water-index definitions.
- Input calibrated reflectance; caller applies physical scale and offset before the kernel or file wrapper. Array mask True=valid; finite nodata must be included in it. Exclude non-finite inputs and zero denominators; output float32/NaN without clipping.
- File wrapper accepts one aligned multi-band GeoTIFF and two explicit 1-based bands, reads bounded windows and honors source nodata/internal validity. Write a single-band float32 NDMI GeoTIFF, preserving CRS and grid and replacing dtype/nodata/description.
- Implement a private normalized-difference helper shared only within this contribution; all four indices ship together. Reject mismatched shapes, missing CRS and existing output paths with toolkit errors.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Implement all four indices together: NDVI=(NIR-red)/(NIR+red), NBR=(NIR-SWIR2)/(NIR+SWIR2), NDMI=(NIR-SWIR1)/(NIR+SWIR1), dNBR=NBR_before-NBR_after. Accept supplied reflectance arrays or mapped GeoTIFF bands; do not infer sensor bands. dNBR array inputs are precomputed NBR; raster inputs are explicitly documented single-band NBR maps.
- [ ] Promote integers before addition/subtraction, initialize invalid output to NaN and exclude zero denominator/nodata/nonfinite values. Require matching CRS, affine, extent and dimensions for raster comparisons; reject mismatches with actionable guidance to Rasterio directly. No alignment contribution is required. Distinguish burn severity/change assessment from active-fire detection; document calibration, seasonality and interpretation limits.
- [ ] Numerical values match `(nir - red) / (nir + red)` within a documented float32 tolerance.
- [ ] Invalid pixels and zero denominators produce NaN without uncontrolled warnings.
- [ ] Windowed GeoTIFF output matches the kernel and preserves the source grid.
- [ ] Numerical values match `(nir - swir2) / (nir + swir2)` within a documented float32 tolerance.
- [ ] dNBR uses documented pre-minus-post order with no implicit scaling.
- [ ] Mismatched grids or invalid temporal order fail before writing.
- [ ] Both source invalidities are preserved and windowed output matches the kernel.
- [ ] NDMI matches the stated NIR/SWIR1 formula and documented band examples.
- [ ] Invalid pixels map to NaN and input arrays remain unchanged.
- [ ] Windowed file output preserves the grid with correct count/dtype/nodata.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Hand-computed positive/zero/negative ratios, integer overflow cases, NaN/infinity, finite nodata via valid_mask, zero denominator, shape mismatch and all-invalid arrays.
- Synthetic multi-band GeoTIFF with valid zero reflectance, nodata islands and small uneven windows; compare wrapper with kernel, assert single-band float32 output/CRS/transform/nodata and bounded reads.
- Known positive/negative/zero differences; union of invalid masks, scaled-input assumptions, overflow-safe conversion and array shape errors.
- Generate two synthetic dated NBR GeoTIFFs through the NBR API; test shifted/rotated grids, CRS mismatch, out-of-order/naive dates and windowed equality. Validate output metadata and provenance.
- Hand-computed ratio cases; SWIR1 vs SWIR2 distinction using synthetic bands; invalid-mask union, non-finite inputs, zero denominator and signed/integer arithmetic.
- Synthetic GeoTIFF wrapper round trip with selected bands, nodata and uneven windows; compare array output, preserved georeferencing and bounded pixel reads.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/spectral/indices`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/spectral/indices/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No active-fire detector, automatic sensor recognition or mandatory alignment module.

## References

- [USGS NDVI definition and band mappings](https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index)
- [NumPy divide and conditional output](https://numpy.org/doc/stable/reference/generated/numpy.divide.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)
- [USGS NBR definition and band mappings](https://www.usgs.gov/landsat-missions/landsat-normalized-burn-ratio)
- [Key and Benson (2006), FIREMON Landscape Assessment](https://www.fs.usda.gov/rm/pubs_series/rmrs/gtr/rmrs_gtr164/rmrs_gtr164_13_land_assess.pdf)
- [USGS NDMI definition and band mappings](https://www.usgs.gov/landsat-missions/normalized-difference-moisture-index)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
