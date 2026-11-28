<!-- eo-toolkit-roadmap:eo-roadmap-10 -->

## Background and motivation

Multisensor and regional EO products require well-defined CRS transformations. Delegating numerical warping to GDAL avoids custom projection code and helps control working memory.

## Objective

Implement explicit GeoTIFF reprojection with either a supplied destination grid or a calculated grid.

## Implementation requirements

- **Target:** `src/eo_toolkit/preprocessing/reprojection.py; share a private warp helper with preprocessing/resampling.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
reproject_raster(source: PathInput, destination: PathInput, *, dst_crs: CRS, target: RasterMetadata | None = None, resolution: float | tuple[float, float] | None = None, resampling: Resampling = Resampling.nearest, warp_mem_limit_mb: int = 64) -> RasterMetadata
```

- Use rasterio.warp.calculate_default_transform and reproject; source/output are local GeoTIFFs. Accept target grid OR resolution, never conflicting definitions; validate target CRS matches dst_crs and explicit dimensions/transform are usable.
- Preserve band count, order and descriptions. Recompute CRS, transform, extent, resolution and dimensions; define interpolation dtype and destination nodata consistently with the resampling API. Missing source CRS must fail, never be guessed.
- Honor source nodata/validity and initialize uncovered pixels as invalid. Document axis-order behavior and limitations near poles/antimeridian, transformation-grid availability and unsupported geometry rather than quietly producing a misleading image.
- Reuse a private bounded GDAL warp helper; expose positive warp memory limit, release datasets on error and refuse accidental overwrites. No whole-raster NumPy buffers or custom projection math.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Output is in the requested CRS/grid and metadata agrees with Rasterio control values.
- [ ] No-data outside source coverage and source band semantics are preserved.
- [ ] Invalid grid requests fail clearly and processing uses the configured memory limit.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Small geographic/projected fixtures with known control points and destination bounds; same-CRS identity and explicit reference-grid cases.
- Test missing/invalid CRS, conflicting target/resolution, invalid resolution, masked/nodata borders, changed pixel size and multiple bands. Compare values/georeferencing against direct Rasterio reference within documented tolerances; instrument bounded behavior.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #9 — Required: share warp/grid-validation semantics and avoid a second resampling implementation.

## Out of scope

Vector reprojection APIs, CRS definition databases, distributed warping and automatic multisensor alignment.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)
- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
