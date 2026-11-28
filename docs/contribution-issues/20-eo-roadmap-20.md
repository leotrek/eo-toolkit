<!-- eo-toolkit-roadmap:eo-roadmap-20 -->

## Background and motivation

EO products need physically meaningful area in square metres or hectares. Counting degree-space pixels or treating every projected CRS as equal-area can misstate wildfire/flood extent.

## Objective

Implement CRS-aware polygon area calculation with explicit ellipsoidal or suitable equal-area-planar modes.

## Implementation requirements

- **Target:** `src/eo_toolkit/postprocessing/area.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
geometry_area(geometry: Mapping[str, object], *, crs: CRS, unit: Literal["m2", "ha", "km2"] = "m2", method: Literal["geodesic", "planar_equal_area"] = "geodesic") -> float; feature_areas(features: Iterable[Mapping[str, object]], *, crs: CRS, unit="m2", method="geodesic") -> Iterator[float]
```

- Input GeoJSON-like Polygon/MultiPolygon geometries in an explicit CRS, not necessarily RFC 7946 coordinates. Output finite nonnegative areas; support interior rings and multi-part geometries, with 1 ha=10,000 m² and 1 km²=1,000,000 m².
- Use PyProj Geod and Transformer with explicit longitude/latitude order for geodesic mode; transform projected inputs back to the CRS geodetic coordinates. Establish ring orientation and hole subtraction explicitly; document geodesic-edge interpretation and densification assumptions for projected straight edges.
- Planar mode must require a documented suitable equal-area projection and convert its coordinate units to metres. Reject geographic-degree planar calculation, unknown CRS and unsuitable projections; do not silently claim distortion-free area for arbitrary projected data.
- Validate geometry structure, finite coordinates and invalid rings; define empty geometry result zero, reject non-polygon types, and document antimeridian/polar/large-hemisphere limitations with explicit rejections when unsupported. Iterate features individually, with no mandatory GeoPandas.
- **Recommended libraries/dependencies:** PyProj in a geospatial optional extra; add Shapely only with a documented validation need and dependency justification.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Square-metre/hectare/km² conversion is correct and holes subtract regardless of ring order.
- [ ] Geodesic and permitted planar modes meet documented reference tolerances.
- [ ] CRS/geometry limitations fail informatively and features process lazily.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Known projected equal-area rectangles, ellipsoid reference polygons, holes, reversed orientation, MultiPolygon parts and exact unit conversions.
- Cross-check against independent PyProj reference calculations; test degree-space planar rejection, invalid geometries, empty features and antimeridian policy. Integration accepts synthetic source-CRS feature mappings (polygonization is not a prerequisite).
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Raster cell-area grids, burn extent classification, geometry repair, area statistics dashboards and acquisition.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [PyProj Geod area calculations](https://pyproj4.github.io/pyproj/stable/api/geod.html)
- [RFC 7946 GeoJSON specification](https://www.rfc-editor.org/rfc/rfc7946)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
