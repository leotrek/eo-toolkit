<!-- eo-toolkit-roadmap:eo-roadmap-09 -->

## Background and motivation

EO bands often have different pixel sizes. Explicit same-CRS resampling makes their grids usable together without pretending that interpolated pixels add information.

## Objective

Implement a local GeoTIFF resampling utility for an explicitly defined destination grid in the same CRS.

## Implementation requirements

- **Target:** `src/eo_toolkit/preprocessing/resampling.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
resample_raster(source: PathInput, destination: PathInput, *, target: RasterMetadata, resampling: Resampling, categorical: bool = False, warp_mem_limit_mb: int = 64) -> RasterMetadata
```

- Input/output local GeoTIFF and a destination grid contract; use target CRS/transform/width/height only, deriving output count/descriptions from source. Require source and target CRS equivalence; route CRS changes to reprojection rather than duplicating that API.
- Support nearest, bilinear, cubic and average using Rasterio/GDAL. Require an explicit method; categorical=True permits nearest only. Preserve integer class dtype for nearest and choose/document float32 for continuous interpolation unless a safe explicit dtype is agreed.
- Propagate source validity into destination nodata, including uncovered pixels; require explicit resolution of sources with internal masks but no numeric nodata. Update output dtype, nodata, bounds and resolution consistently; never use zero as an implicit missing-data value.
- Use dataset-band warping or bounded destination windows and a configurable positive GDAL warp memory limit. Preserve band order/descriptions, refuse overwrite and wrap Rasterio failures. Scope is a single source grid, not multisensor matching.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] All supported methods produce the requested same-CRS grid and documented dtype.
- [ ] Categorical output creates no new class values and invalid pixels remain invalid.
- [ ] Configured memory bound is passed to the warp operation and read behavior is bounded.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic constant/gradient rasters for up/downsampling, known nearest and average results, categorical integrity and requested dimensions/extents.
- Cover nodata islands, uncovered destination areas, multiple bands, invalid memory limits, missing/mismatched CRS and rotated grids or an explicit tested rejection. Assert no full source NumPy allocation; GeoTIFF round-trip metadata.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Changing CRS, automatic grid selection, pan sharpening, super-resolution and scientific fusion.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)
- [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
