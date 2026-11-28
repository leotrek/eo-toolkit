<!-- eo-toolkit-roadmap:eo-roadmap-08 -->

## Background and motivation

Clouds and their shadows can mimic vegetation or burn changes. L2A scene classification provides an interpretable lightweight mask without an ML runtime.

## Objective

Derive a configurable validity mask from a supplied Sentinel-2 L2A Scene Classification Layer (SCL) and apply it to aligned reflectance data.

## Implementation requirements

- **Target:** `src/eo_toolkit/preprocessing/cloud_masking.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
scl_valid_mask(scl: NDArray, *, excluded_classes: Sequence[int] = (0, 1, 3, 8, 9, 10)) -> NDArray[np.bool_]; apply_scl_mask(data: NDArray, metadata: RasterMetadata, scl: NDArray, scl_metadata: RasterMetadata, *, excluded_classes=(0, 1, 3, 8, 9, 10)) -> tuple[NDArray, RasterMetadata]
```

- Input categorical SCL array/metadata and aligned multispectral arrays, with an example reading GeoTIFFs via io. Mask no-data, saturated/defective, shadow, medium/high cloud and cirrus by default; document the configurable snow/ice and low-probability policies with verified class meanings.
- Return a boolean valid mask (True means usable); applying it yields float32 reflectance with NaN nodata, preserving existing invalidity, CRS, transform, dimensions and descriptions. Do not confuse mask polarity with Rasterio feature masks.
- Reject grid mismatches instead of aligning implicitly. SCL often differs from reflectance resolution: direct users to nearest-neighbor resampling; reject fractional or unknown class codes and missing SCL explicitly.
- Use vectorized NumPy membership/boolean operations on caller-sized windows; support tile-wise use with identical results. Explain that SCL is a supplied product, not a newly implemented cloud detector.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Default clouds/shadows and invalid source pixels are excluded with documented polarity.
- [ ] Grid mismatches fail before pixel operations; categorical alignment uses nearest neighbor.
- [ ] Tile-wise and whole-array application agree and georeferencing is preserved.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic raster containing every documented SCL class, custom exclusions, preexisting nodata, unknown classes, shape/CRS/transform mismatch and all-cloud windows.
- Offline integration reads tiny aligned reflectance/SCL GeoTIFFs, applies the mask and writes output; demonstrate nearest-neighbor alignment of a coarse SCL using the resampling API.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #9 — Required for integration example with different SCL/reflectance resolutions; masking kernel itself accepts only aligned inputs.

## Out of scope

s2cloudless/ML models, cloud-shadow projection, atmospheric correction, acquisition and automatic morphological dilation.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Copernicus Sentinel-2 L2A bands and scene classification](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html)
- [Rasterio resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
