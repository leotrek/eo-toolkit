<!-- eo-toolkit-roadmap:eo-roadmap-13 -->

## Background and motivation

Comparing pre- and post-fire NBR can quantify spectral change. Correct sign, timing and identical grids are necessary before any ecological interpretation.

## Objective

Implement dNBR as pre-fire NBR minus post-fire NBR, with strict raster-grid checks and explicit dates/provenance.

## Implementation requirements

- **Target:** `src/eo_toolkit/spectral/dnbr.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
dnbr(pre_nbr: NDArray, post_nbr: NDArray, *, valid_mask: NDArray | None = None) -> NDArray[np.float32]; dnbr_raster(pre_path: PathInput, post_path: PathInput, destination: PathInput, *, pre_time: datetime, post_time: datetime, window_size=(512, 512)) -> RasterMetadata
```

- Accept unscaled floating NBR arrays or two single-band GeoTIFF NBR products; require identical shapes and, for files, equivalent CRS, transform and dimensions using a documented strict tolerance. Reject mismatches instead of warping implicitly.
- Output float32 `pre_nbr - post_nbr`, NaN wherever either observation is invalid; promote before subtraction, do not clip and do not silently multiply by 1000. Document sign and any source NBR scale conversion callers must perform.
- Require timezone-aware pre_time < post_time for file processing; keep timestamps and source identity in a documented sidecar/provenance return, not extra fields silently added to RasterMetadata.
- Read paired windows and write one output band with preserved grid, NaN nodata and dNBR description; preserve no stale NBR band label. Use the NBR API for examples, without reimplementing it.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] dNBR uses documented pre-minus-post order with no implicit scaling.
- [ ] Mismatched grids or invalid temporal order fail before writing.
- [ ] Both source invalidities are preserved and windowed output matches the kernel.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Known positive/negative/zero differences; union of invalid masks, scaled-input assumptions, overflow-safe conversion and array shape errors.
- Generate two synthetic dated NBR GeoTIFFs through the NBR API; test shifted/rotated grids, CRS mismatch, out-of-order/naive dates and windowed equality. Validate output metadata and provenance.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #12 — Required: use NBR outputs and examples; alignment is an explicit caller precondition, not an implementation blocker.

## Out of scope

Burn-severity thresholds/classes, field calibration, automatic pre/post scene selection, reprojection and relative dNBR.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Key and Benson (2006), FIREMON Landscape Assessment](https://www.fs.usda.gov/rm/pubs_series/rmrs/gtr/rmrs_gtr164/rmrs_gtr164_13_land_assess.pdf)
- [USGS NBR definition and band mappings](https://www.usgs.gov/landsat-missions/landsat-normalized-burn-ratio)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
