<!-- eo-toolkit-roadmap:eo-roadmap-17 -->

## Background and motivation

A co-registered multi-band product can support downstream wildfire and other EO analyses, but stacking must retain physical units and must not imply scientific sensor fusion.

## Objective

Implement bounded concatenation of already aligned optical and thermal raster bands with explicit per-band provenance.

## Implementation requirements

- **Target:** `src/eo_toolkit/fusion/stacking.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
stack_rasters(sources: Sequence[PathInput], destination: PathInput, *, band_specs: Sequence[BandSpec], dtype: str = "float32", window_size=(512, 512)) -> RasterMetadata; BandSpec identifies source index/band, output name, units and optional UTC acquisition time
```

- Accept aligned local GeoTIFFs and explicit ordered BandSpecs; output one band-first GeoTIFF plus JSON sidecar mapping each band to source, source band, units, available scale/offset and time. Preserve this extra provenance outside RasterMetadata.
- Require equal CRS, transform, width and height and reject mismatches. Use alignment API explicitly in examples. Do not change temperature/reflectance values or apply radiometric conversion implicitly.
- Choose a common safe output dtype (float32 default) with a documented precision/cast policy; exclude each source nodata/mask and write common NaN nodata for floating output. Reject unsafe requested integer conversions rather than dropping invalidity or precision silently.
- Read/write window-by-window, preserve caller band order and descriptions, validate metadata/units count, and refuse source/output collisions and existing destinations. Acquisition times remain per-band, not falsely one common scene time.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Output ordering, values and per-band source/unit/time mapping match BandSpecs.
- [ ] Only matching grids stack; source invalidity survives common dtype conversion.
- [ ] Windowed output and a reproducible provenance sidecar round-trip successfully.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic aligned optical and thermal rasters with distinct units, dtypes/nodata, known band values and ordering; verify sidecar schema and unmodified sources.
- Reject shifted/same-size-but-different-grid sources, missing CRS, unsafe casting and invalid BandSpecs. Integrate alignment followed by stacking and verify peak reads are window-bounded.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #15 — Required for integration example; core stacking must reject unaligned inputs.

## Out of scope

Temporal matching logic, physical fusion algorithms, temperature calibration, learned representations and automatic alignment inside stacking.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)
- [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
