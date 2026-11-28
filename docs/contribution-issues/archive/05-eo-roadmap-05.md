<!-- eo-toolkit-roadmap:eo-roadmap-05 -->

## Background and motivation

Bounded tile processing makes large optical and thermal rasters manageable on edge and space computers. Stable pixel locations also enable later reconstruction.

## Objective

Implement a lazy deterministic iterator over raster windows with optional overlap and correct per-tile metadata.

## Implementation requirements

- **Target:** `src/eo_toolkit/preprocessing/tiling.py; typed RasterTile record in that module`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
iter_tiles(path: PathInput, *, tile_size: tuple[int, int], overlap: tuple[int, int] = (0, 0), bands: Sequence[int] | None = None) -> Iterator[RasterTile]; RasterTile includes data, metadata, source_window and source grid identity
```

- Define tile_size and overlap as (height, width) in pixels. Traverse row-major with stride tile_size - overlap; clip boundary tiles to source extent, without implicit padding. Validate positive sizes and 0 <= overlap < tile_size on both axes.
- Input local GeoTIFF; output one band-first NumPy tile plus RasterMetadata and source Window at a time. Reuse io read/metadata primitives, but keep a dataset open across iteration rather than reopening for every tile. Close resources on exhaustion, errors and explicit generator close.
- Record stable source CRS/transform/dimensions and requested band order for reconstruction, with a lightweight grid identity that excludes credentials. Preserve nodata and band descriptions and update tile transform, bounds and dimensions.
- Never materialize all tiles or a full raster. Document peak tile allocation and underlying GDAL block-cache effects; retaining yielded tiles is the caller responsibility.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Every source pixel is covered and each tile transform equals the source window transform.
- [ ] Iterator reads no complete image and does not retain previous pixel arrays.
- [ ] Clipped edge behavior, overlap and generator lifecycle are tested.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Tiny odd-sized multi-band raster with exact and clipped boundaries, overlap, tiles larger than image, single pixel and rotated transform.
- Assert complete coverage and deterministic windows; record read calls to ensure window-bounded requests. Verify early-close cleanup, band descriptions, nodata and invalid tile settings. Integrate tile writes and reads without a reconstruction algorithm.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Image pyramids, distributed execution, padded halos, augmentation, model inference and tile reconstruction.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
