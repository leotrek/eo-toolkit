<!-- eo-toolkit-roadmap:eo-roadmap-18 -->

## Background and motivation

Window processing needs a reliable way to put derived tiles back on their original grid. Reconstruction must handle overlaps and invalid pixels without allocating the full result.

## Objective

Reconstruct GeoTIFF products from typed source-window tiles using an explicit output grid and deterministic overlap policy.

## Implementation requirements

- **Target:** `src/eo_toolkit/postprocessing/reconstruction.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
reconstruct_tiles(tiles: Iterable[RasterTile], destination: PathInput, *, target: RasterMetadata, overlap: Literal["error", "first", "last"] = "error") -> RasterMetadata
```

- Input lazy RasterTile objects from tiling (including source Window/grid identity), with possibly processed data and matching tile metadata. Output local GeoTIFF on the explicit target grid, whose count/dtype/nodata describe the derived product.
- Validate each tile integer window, shape, CRS, affine relationship and source grid identity. Support clipped edges, shuffled input order and explicit first/last valid-pixel precedence; overlap=error rejects multiply covered valid pixels. Default never invents averaging.
- Leave gaps as target nodata and return/report missing coverage. Tile nodata must not erase valid pixels under first/last policies. Require representable target nodata when gaps are possible and reject inconsistent dtype/band semantics.
- Use Rasterio window writes; do not collect tiles or allocate a whole output array. For overlap/coverage accounting use a bounded-memory window strategy or disk-backed occupancy raster, documenting disk usage, cleanup and failure/partial-output behavior.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Non-overlapping complete reconstruction equals the original source values and grid.
- [ ] Overlap and gap policies are deterministic, explicit and tested.
- [ ] Neither tiles nor output occupancy are accumulated in full RAM.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Round-trip synthetic odd-sized, rotated multi-band rasters through non-overlap tiling and reconstruction; exact values/grid/nodata/descriptions must survive.
- Exercise clipped/shuffled/duplicate/overlapping/missing tiles, first/last nodata precedence, invalid grid identity and early generator failure. Instrument bounded pixel/occupancy allocation and temporary-file cleanup.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #5 — Required: RasterTile/source-window contract.

## Out of scope

Weighted blending, seam removal, arbitrary mosaicking across grids, reprojection and distributed tile scheduling.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
