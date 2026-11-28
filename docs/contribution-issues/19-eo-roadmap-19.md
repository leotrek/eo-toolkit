<!-- eo-toolkit-roadmap:eo-roadmap-19 -->

## Background and motivation

Georeferenced categorical masks often need vector boundaries for mapping and downstream products. Established GDAL extraction avoids custom contour algorithms.

## Objective

Expose typed polygon feature iteration from a categorical mask and its raster metadata.

## Implementation requirements

- **Target:** `src/eo_toolkit/postprocessing/polygonization.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
polygonize_mask(mask: NDArray, metadata: RasterMetadata, *, valid_mask: NDArray | None = None, connectivity: Literal[4, 8] = 4, include_values: Sequence[int] | None = None) -> Iterator[dict[str, object]]; polygonize_raster(path: PathInput, *, band: int = 1, connectivity=4, include_values=None) -> Iterator[dict[str, object]]
```

- Accept a single-band bool/integer categorical array with matching RasterMetadata or local categorical GeoTIFF. Use rasterio.features.shapes with the true affine transform and validity mask; no default full-array conversion for the path API.
- Yield GeoJSON-like Feature mappings with class value and stable feature identifier; coordinates remain in source CRS, which must be returned/documented alongside the iterator and never mislabeled RFC 7946 GeoJSON.
- Exclude nodata/invalid pixels, preserve holes and disconnected regions, expose 4/8 connectivity and explicit included classes. Reject continuous float inputs or unsupported dtypes instead of silently quantizing; bool may be converted safely to uint8.
- File iterator should use a Rasterio band source where supported and release datasets on early close. Document that GDAL polygonization memory depends on connected-region complexity and is not strictly bounded by raster window size; avoid naive independent tile polygons and seam artifacts.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Round-trip rasterization reproduces included valid classes with documented connectivity.
- [ ] Coordinates reflect CRS/transform and holes/nodata are preserved.
- [ ] Path API avoids full NumPy read and documents GDAL complexity limits.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Tiny categorical masks with holes, diagonal adjacency, multi-class regions, nontrivial/rotated affine, nodata and excluded classes.
- Rasterize extracted shapes back to the source grid and compare valid classes; verify areas/bounds in source CRS. Test unsupported types, shape/CRS errors, empty output and early-close lifecycle using offline GeoTIFFs.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Vector simplification, tile seam merging, geographic area calculation and RFC 7946 file export.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio vector feature extraction](https://rasterio.readthedocs.io/en/stable/topics/features.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
