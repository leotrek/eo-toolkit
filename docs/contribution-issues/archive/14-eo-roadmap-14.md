<!-- eo-toolkit-roadmap:eo-roadmap-14 -->

## Background and motivation

NDMI provides a vegetation moisture-related spectral feature useful across vegetation and wildfire workflows. A window-sized kernel keeps this feature accessible on small devices.

## Objective

Implement NDMI for calibrated NIR and SWIR1 reflectance with the same validity contract as other normalized-difference indices.

## Implementation requirements

- **Target:** `src/eo_toolkit/spectral/ndmi.py; export through spectral/__init__.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
ndmi(nir: NDArray, swir1: NDArray, *, valid_mask: NDArray | None = None) -> NDArray[np.float32]; ndmi_raster(source: PathInput, destination: PathInput, *, bands: tuple[int, int], window_size=(512, 512)) -> RasterMetadata
```

- Compute `(nir - swir1) / (nir + swir1)` after float promotion on equal-shaped arrays. Explicitly use SWIR1, distinguishing this from NBR SWIR2 and green/NIR water-index definitions.
- Input calibrated reflectance; caller applies physical scale and offset before the kernel or file wrapper. Array mask True=valid; finite nodata must be included in it. Exclude non-finite inputs and zero denominators; output float32/NaN without clipping.
- File wrapper accepts one aligned multi-band GeoTIFF and two explicit 1-based bands, reads bounded windows and honors source nodata/internal validity. Write a single-band float32 NDMI GeoTIFF, preserving CRS and grid and replacing dtype/nodata/description.
- Reuse a private normalized-difference helper if present; do not require NDVI/NBR implementation or add new dependencies. Reject mismatched shapes, missing CRS and existing output paths with toolkit errors.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] NDMI matches the stated NIR/SWIR1 formula and documented band examples.
- [ ] Invalid pixels map to NaN and input arrays remain unchanged.
- [ ] Windowed file output preserves the grid with correct count/dtype/nodata.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Hand-computed ratio cases; SWIR1 vs SWIR2 distinction using synthetic bands; invalid-mask union, non-finite inputs, zero denominator and signed/integer arithmetic.
- Synthetic GeoTIFF wrapper round trip with selected bands, nodata and uneven windows; compare array output, preserved georeferencing and bounded pixel reads.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Moisture retrieval calibration, drought/fire risk prediction, acquisition, automatic band discovery and threshold classifiers.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [USGS NDMI definition and band mappings](https://www.usgs.gov/landsat-missions/normalized-difference-moisture-index)
- [NumPy divide and conditional output](https://numpy.org/doc/stable/reference/generated/numpy.divide.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
