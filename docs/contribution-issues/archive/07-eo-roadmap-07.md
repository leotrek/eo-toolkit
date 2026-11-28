<!-- eo-toolkit-roadmap:eo-roadmap-07 -->

## Background and motivation

Numerically comparable rasters support downstream EO methods, but invalid pixels and per-band physical scales must not be lost. Bounded processing matters more than global in-memory convenience.

## Objective

Implement explicit per-band min-max and z-score normalization for arrays and windowed GeoTIFF files.

## Implementation requirements

- **Target:** `src/eo_toolkit/preprocessing/normalization.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
normalize_array(data: NDArray, metadata: RasterMetadata, *, method: Literal["minmax", "zscore"], statistics: NormalizationStatistics | None = None) -> tuple[NDArray, RasterMetadata, NormalizationStatistics]; normalize_raster(source: PathInput, destination: PathInput, *, method, window_size=(512, 512), statistics=None) -> NormalizationStatistics
```

- Accept band-first numeric arrays and matching metadata, or local GeoTIFF paths. Return float32 normalized data with NaN nodata, unchanged grid and descriptions indicating normalization; keep method, original units and statistics in a separate JSON-serializable provenance record.
- Min-max is (x-min)/(max-min); z-score is (x-mean)/std with population standard deviation. Use per-band valid pixels, excluding nodata, masks, NaN and infinity. Document constant-band output zero for valid pixels and an explicit all-invalid band error.
- Allow caller-supplied per-band statistics for comparable scenes; do not silently clip values outside the fitted min/max. Separate numerical normalization from sensor radiometric scale/offset calibration.
- File processing uses bounded windows and a stable streaming statistics pass followed by a writing pass, with float64 accumulators. Do not concatenate tiles or call read() without a window. Preserve source grid and refuse accidental output overwrite.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Both methods match hand-computed valid-pixel values and exclude invalid samples.
- [ ] Windowed results agree with array results without whole-raster allocation.
- [ ] Statistics/provenance serialize to JSON and support reuse on another scene.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Known arrays for both formulas, integer promotion, per-band statistics, constant/all-invalid bands, finite/NaN nodata and extreme values.
- Compare full-array and multiple-window file outputs/statistics within documented tolerance; supplied statistics must yield consistent output across scene partitions. Verify metadata and bounded read sizes.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Histogram equalization, percentile fitting, ML-specific normalization, atmospheric correction and sensor calibration.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [NumPy divide and conditional output](https://numpy.org/doc/stable/reference/generated/numpy.divide.html)
- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
