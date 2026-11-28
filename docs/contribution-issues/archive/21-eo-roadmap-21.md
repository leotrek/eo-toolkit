<!-- eo-toolkit-roadmap:eo-roadmap-21 -->

## Background and motivation

Interoperable vector products need standards-compliant longitude/latitude coordinates and strict JSON, rather than source-CRS coordinates with an obsolete crs member.

## Objective

Write feature iterables to RFC 7946 FeatureCollection files with explicit source CRS and bounded buffering.

## Implementation requirements

- **Target:** `src/eo_toolkit/postprocessing/geojson.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
write_geojson(features: Iterable[Mapping[str, object]], destination: PathInput, *, source_crs: CRS, precision: int | None = None) -> None
```

- Accept GeoJSON-like Features with JSON-compatible properties and Polygon/MultiPolygon/Point geometry; require source CRS. Output UTF-8 RFC 7946 FeatureCollection using WGS84 longitude,latitude, no legacy crs member and no NaN/Infinity.
- Use established coordinate transformation (Rasterio transform_geom or optional PyProj) with explicit axis-order semantics. Preserve feature IDs/properties, polygon holes and geometry types; validate structures and finite coordinates before publication.
- Stream the FeatureCollection prefix/features/suffix to a temporary sibling file and replace only after successful completion; refuse an existing destination. Empty input yields a valid empty collection. Explicit precision rounds only when requested and must reject collapsed/invalid rings.
- Document and test antimeridian behavior: split correctly using established tooling or reject crossing geometries with an actionable limitation; never emit an unnoticed world-spanning polygon. Skip collection bbox initially to avoid misleading wrap bounds and extra passes.
- **Recommended libraries/dependencies:** Standard-library json and Rasterio transform_geom; reuse optional PyProj only if needed, without requiring GeoPandas.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Output parses as a valid FeatureCollection with WGS84 lon/lat and strict JSON.
- [ ] IDs, properties and holes survive; unsupported crossing/rounding cases are explicit.
- [ ] Input is consumed incrementally and failed exports do not finalize a file.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic point/polygon/multipart features in WGS84 and a projected CRS, holes, IDs, Unicode properties, empty collections and strict JSON parsing.
- Exercise invalid geometry/properties, non-finite values, axis-order control points, generator failure, collapsed precision and antimeridian policy. Integration round-trips a GeoTIFF-derived polygon through polygonization then export; verify no partial final output and lazy consumption.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #19 — Required for polygonization-to-export integration example; exporter accepts generic features independently.

## Out of scope

Shapefile/GeoPackage export, geometry repair/simplification, web maps, area calculations and STAC publishing.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [RFC 7946 GeoJSON specification](https://www.rfc-editor.org/rfc/rfc7946)
- [Rasterio vector feature extraction](https://rasterio.readthedocs.io/en/stable/topics/features.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
