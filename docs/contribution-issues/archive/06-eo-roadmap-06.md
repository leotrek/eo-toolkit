<!-- eo-toolkit-roadmap:eo-roadmap-06 -->

## Background and motivation

Applications need an explicit, reproducible band order. The I/O layer already reads numbered bands; a small semantic wrapper can add named selection without duplicating raster reads.

## Objective

Add a selection utility that resolves explicit band names and indices to existing selected-band I/O.

## Implementation requirements

- **Target:** `src/eo_toolkit/preprocessing/bands.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
select_bands(path: PathInput, bands: Sequence[int | str], *, band_map: Mapping[str, int] | None = None, window: Window | None = None) -> tuple[NDArray, RasterMetadata]
```

- Accept local GeoTIFF, nonempty requested band order, optional caller-provided name-to-1-based-index map and optional integer Window; return the existing (array, metadata) contract.
- Resolve names only from an explicit map or unambiguous nonempty source descriptions; reject missing/ambiguous names, mixed conflicting maps, invalid indices and duplicate requested bands with clear errors. Do not infer a satellite from filenames.
- Delegate pixel reads to io.read_geotiff(bands=..., window=...). Preserve selected descriptions, dtype, nodata, CRS and window transform; output count follows selection.
- Read only selected bands/window and avoid extra copies or full-image reads. Document that caller band maps are trusted semantic input, not automatic physical wavelength discovery.
- **Recommended libraries/dependencies:** NumPy and Rasterio; no new runtime dependency expected.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Requested bands appear in exact caller order with matching metadata.
- [ ] Named selection rejects ambiguity and reuses existing selected-band I/O.
- [ ] No acquisition or sensor-specific dependencies are introduced.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic raster with known pixel values/descriptions; test numeric, named and mixed order, explicit mapping, absent/duplicate descriptions, duplicates and unknown names.
- Verify selected window metadata and exact arrays, invalid map values and unchanged source file. Integration test passes selected result to write_geotiff.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Acquisition, resampling, automatic sensor recognition, wavelength interpolation and spectral index computation.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
