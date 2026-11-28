<!-- eo-toolkit-roadmap:eo-roadmap-11 -->

## Background and motivation

Normalized Difference Vegetation Index (NDVI) provides a compact EO feature that can be calculated on individual windows using only NumPy. Explicit validity handling is essential for reliable downstream interpretation.

## Objective

Implement the NDVI array kernel and a bounded GeoTIFF convenience function.

## Implementation requirements

- **Target:** `src/eo_toolkit/spectral/ndvi.py; expose public functions from spectral/__init__.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
ndvi(nir: NDArray, red: NDArray, *, valid_mask: NDArray | None = None) -> NDArray[np.float32]; ndvi_raster(source: PathInput, destination: PathInput, *, bands: tuple[int, int], window_size=(512, 512)) -> RasterMetadata
```

- Calculate `(nir - red) / (nir + red)` on identically shaped, pre-calibrated reflectance arrays; cast before subtraction/addition to avoid integer overflow. Explicitly distinguish red from NIR; document example Landsat 8/9 and Sentinel-2 band mappings without hardcoding them into numerical code.
- Use float32 output with NaN nodata for masked, non-finite inputs and zero denominators. Explicit boolean valid_mask has True=valid; array callers must encode finite nodata into this mask. Do not blindly clip ratios to [-1, 1] or assume negative calibrated reflectance is impossible.
- File wrapper selects two 1-based bands from one co-registered GeoTIFF, excludes finite/NaN nodata and Rasterio invalid masks, and processes integer windows. Output one float32 GeoTIFF band with source CRS/grid and an index description; refuse missing CRS or output overwrite.
- Input arrays must already have physically correct reflectance scale AND additive offset applied; this issue does not infer calibration from filenames or normalize raw DNs. Reuse a small private normalized-difference helper if already available, without requiring another index issue.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Numerical values match `(nir - red) / (nir + red)` within a documented float32 tolerance.
- [ ] Invalid pixels and zero denominators produce NaN without uncontrolled warnings.
- [ ] Windowed GeoTIFF output matches the kernel and preserves the source grid.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Hand-computed positive/zero/negative ratios, integer overflow cases, NaN/infinity, finite nodata via valid_mask, zero denominator, shape mismatch and all-invalid arrays.
- Synthetic multi-band GeoTIFF with valid zero reflectance, nodata islands and small uneven windows; compare wrapper with kernel, assert single-band float32 output/CRS/transform/nodata and bounded reads.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Acquisition, calibration, resampling, cloud detection, threshold classification, ML and a new CLI subcommand.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [USGS NDVI definition and band mappings](https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index)
- [NumPy divide and conditional output](https://numpy.org/doc/stable/reference/generated/numpy.divide.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
