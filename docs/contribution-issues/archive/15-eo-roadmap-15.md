<!-- eo-toolkit-roadmap:eo-roadmap-15 -->

## Background and motivation

Combining observations requires matching pixel footprints, not merely matching image shape. A reference-grid alignment layer makes this requirement explicit for any sensor.

## Objective

Align one or more local rasters to a caller-selected reference grid by composing existing warp utilities.

## Implementation requirements

- **Target:** `src/eo_toolkit/fusion/alignment.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
align_rasters(sources: Sequence[PathInput], destinations: Sequence[PathInput], *, reference: PathInput | RasterMetadata, resampling: Sequence[Resampling], warp_mem_limit_mb: int = 64) -> list[RasterMetadata]
```

- Inputs are GeoTIFF paths and explicit reference path/grid; produce one aligned GeoTIFF per source, preserving individual band counts, descriptions, units and acquisition provenance. Do not concatenate rasters here.
- Output CRS, affine transform, width and height must match the reference within a documented numeric tolerance. Reference metadata supplies spatial grid only, never overwrites source band dtype/count/nodata. Document full-reference extent as the initial coverage policy.
- Require explicit resampling per source; categorical sources use nearest neighbor. Route same-CRS grid changes to resampling and different CRSs to reprojection; preserve validity and mark uncovered reference areas as nodata.
- Process sources sequentially with bounded warp memory; reject missing CRS, duplicate destinations and source/output collisions. Define non-overlapping-source behavior (all-invalid output with a diagnostic) and partial-output cleanup policy.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] All output grids match the reference and preserve their own band semantics.
- [ ] Same/different CRS paths reuse shared preprocessing APIs without duplicate warp code.
- [ ] Coverage and failure policies are documented and tested.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic sources with shifted origins, differing resolution/CRS, rotated grids, partial/no overlap and internal nodata; known impulse/coordinate-pattern values.
- Integration verifies exact reference grid for every output, no invented valid pixels, categorical integrity and no whole-raster buffering. Test invalid lists, missing CRS and destination collisions.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #9 — Required: same-CRS resampling.
- #10 — Required: CRS-changing reprojection.

## Out of scope

Image feature registration, parallax/orthorectification, learned fusion, stacking and automatic target-grid heuristics.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)
- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
