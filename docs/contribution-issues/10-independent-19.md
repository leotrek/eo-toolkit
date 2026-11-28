<!-- eo-toolkit-roadmap:eo-roadmap-19 -->

# Implement geospatial feature extraction

## Background and motivation

Georeferenced categorical masks often need vector boundaries for mapping and downstream products. Established GDAL extraction avoids custom contour algorithms. EO products need physically meaningful area in square metres or hectares. Counting degree-space pixels or treating every projected CRS as equal-area can misstate wildfire/flood extent. Interoperable vector products need standards-compliant longitude/latitude coordinates and strict JSON, rather than source-CRS coordinates with an obsolete crs member.

## Objective

Deliver polygonization, valid Polygon/MultiPolygon geometries, disconnected regions/holes, minimum area, optional metric simplification and geometry validation/repair in one module. Use Rasterio shapes plus Shapely/PyProj directly; report collapsed or unrepairable geometry explicitly.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/postprocessing/features/`
- Tests and private synthetic fixtures: `tests/unit/postprocessing/features/`
- Executable examples and configuration: `examples/postprocessing/features/`
- API and usage documentation: `docs/contributions/postprocessing-features.md`
- Optional dependencies: `src/eo_toolkit/postprocessing/features/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
polygonize_raster(path, *, foreground_classes, connectivity=4) -> Iterator[Feature]; geometry_area(geometry, *, crs, unit="m2", method="geodesic") -> float; extract_features(path, destination, *, foreground_classes, min_area_m2=0, simplify_m=None, metadata=None) -> FeatureSummary
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Deliver polygonization, valid Polygon/MultiPolygon geometries, disconnected regions/holes, minimum area, optional metric simplification and geometry validation/repair in one module. Use Rasterio shapes plus Shapely/PyProj directly; report collapsed or unrepairable geometry explicitly.
- Compute square meters/hectares/square kilometers correctly for geographic and projected CRS, accounting for non-meter projected units. Transform RFC 7946 output to WGS84 longitude/latitude; preserve optional confidence and acquisition properties. Handle empty/nodata masks. No inference, tiling or other postprocessing dependencies.
- Accept a single-band bool/integer categorical array with matching RasterMetadata or local categorical GeoTIFF. Use rasterio.features.shapes with the true affine transform and validity mask; no default full-array conversion for the path API.
- Yield GeoJSON-like Feature mappings with class value and stable feature identifier; coordinates remain in source CRS, which must be returned/documented alongside the iterator and never mislabeled RFC 7946 GeoJSON.
- Exclude nodata/invalid pixels, preserve holes and disconnected regions, expose 4/8 connectivity and explicit included classes. Reject continuous float inputs or unsupported dtypes instead of silently quantizing; bool may be converted safely to uint8.
- File iterator should use a Rasterio band source where supported and release datasets on early close. Document that GDAL polygonization memory depends on connected-region complexity and is not strictly bounded by raster window size; avoid naive independent tile polygons and seam artifacts.
- Input GeoJSON-like Polygon/MultiPolygon geometries in an explicit CRS, not necessarily RFC 7946 coordinates. Output finite nonnegative areas; support interior rings and multi-part geometries, with 1 ha=10,000 m² and 1 km²=1,000,000 m².
- Use PyProj Geod and Transformer with explicit longitude/latitude order for geodesic mode; transform projected inputs back to the CRS geodetic coordinates. Establish ring orientation and hole subtraction explicitly; document geodesic-edge interpretation and densification assumptions for projected straight edges.
- Planar mode must require a documented suitable equal-area projection and convert its coordinate units to metres. Reject geographic-degree planar calculation, unknown CRS and unsuitable projections; do not silently claim distortion-free area for arbitrary projected data.
- Validate geometry structure, finite coordinates and invalid rings; define empty geometry result zero, reject non-polygon types, and document antimeridian/polar/large-hemisphere limitations with explicit rejections when unsupported. Iterate features individually, with no mandatory GeoPandas.
- Accept GeoJSON-like Features with JSON-compatible properties and Polygon/MultiPolygon/Point geometry; require source CRS. Output UTF-8 RFC 7946 FeatureCollection using WGS84 longitude,latitude, no legacy crs member and no NaN/Infinity.
- Use established coordinate transformation (Rasterio transform_geom or optional PyProj) with explicit axis-order semantics. Preserve feature IDs/properties, polygon holes and geometry types; validate structures and finite coordinates before publication.
- Stream the FeatureCollection prefix/features/suffix to a temporary sibling file and replace only after successful completion; refuse an existing destination. Empty input yields a valid empty collection. Explicit precision rounds only when requested and must reject collapsed/invalid rings.
- Document and test antimeridian behavior: split correctly using established tooling or reject crossing geometries with an actionable limitation; never emit an unnoticed world-spanning polygon. Skip collection bbox initially to avoid misleading wrap bounds and extra passes.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. NumPy/Rasterio and standard library, plus Shapely/PyProj isolated in contribution-local requirements for geometry validation, repair and area calculations.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Deliver polygonization, valid Polygon/MultiPolygon geometries, disconnected regions/holes, minimum area, optional metric simplification and geometry validation/repair in one module. Use Rasterio shapes plus Shapely/PyProj directly; report collapsed or unrepairable geometry explicitly.
- [ ] Compute square meters/hectares/square kilometers correctly for geographic and projected CRS, accounting for non-meter projected units. Transform RFC 7946 output to WGS84 longitude/latitude; preserve optional confidence and acquisition properties. Handle empty/nodata masks. No inference, tiling or other postprocessing dependencies.
- [ ] Round-trip rasterization reproduces included valid classes with documented connectivity.
- [ ] Coordinates reflect CRS/transform and holes/nodata are preserved.
- [ ] Path API avoids full NumPy read and documents GDAL complexity limits.
- [ ] Square-metre/hectare/km² conversion is correct and holes subtract regardless of ring order.
- [ ] Geodesic and permitted planar modes meet documented reference tolerances.
- [ ] CRS/geometry limitations fail informatively and features process lazily.
- [ ] Output parses as a valid FeatureCollection with WGS84 lon/lat and strict JSON.
- [ ] IDs, properties and holes survive; unsupported crossing/rounding cases are explicit.
- [ ] Input is consumed incrementally and failed exports do not finalize a file.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Tiny categorical masks with holes, diagonal adjacency, multi-class regions, nontrivial/rotated affine, nodata and excluded classes.
- Rasterize extracted shapes back to the source grid and compare valid classes; verify areas/bounds in source CRS. Test unsupported types, shape/CRS errors, empty output and early-close lifecycle using offline GeoTIFFs.
- Known projected equal-area rectangles, ellipsoid reference polygons, holes, reversed orientation, MultiPolygon parts and exact unit conversions.
- Cross-check against independent PyProj reference calculations; test degree-space planar rejection, invalid geometries, empty features and antimeridian policy. Integration accepts synthetic source-CRS feature mappings (polygonization is not a prerequisite).
- Synthetic point/polygon/multipart features in WGS84 and a projected CRS, holes, IDs, Unicode properties, empty collections and strict JSON parsing.
- Exercise invalid geometry/properties, non-finite values, axis-order control points, generator failure, collapsed precision and antimeridian policy. Integration round-trips a GeoTIFF-derived polygon through this module’s polygonization then export; verify no partial final output and lazy consumption.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/postprocessing/features`.

## Documentation requirements

Document clean-environment installation, optional dependency licensing/platform costs, complete public API and local record schemas, execution examples, expected inputs/outputs, memory/disk costs, failure policies, supported providers/product levels where relevant, and scientific/measurement limitations. Include a tiny offline synthetic example; live acquisition examples are opt-in and use environment credentials. Update only the assigned documentation page for routine work.

## Expected deliverables

- Complete reusable implementation and typed contribution-local contracts.
- Local dependency files when needed, with rationale and install instructions.
- Independent unit tests, synthetic fixtures and mocked-service tests.
- Executable examples and configuration in the assigned directory.
- API/usage documentation, limitations and source attribution.

## Independence requirements

- Must not depend on another open GitHub issue, eo-models, eo-workflows, any other LeoTrek repository or proprietary service.
- Must be independently installable, executable and testable against the current foundation and established third-party libraries.
- Must primarily modify its assigned implementation, test, example and documentation directories.
- Use direct Rasterio/NumPy/PySTAC operations; small private adapter and fixture duplication is acceptable.
- Keep optional dependencies in the assigned requirements files. Base installation and importing unrelated modules must work without them. No shared CLI, registry, parent initialization, global fixtures, workflows or pyproject changes are needed.
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/postprocessing/features/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No inference, web maps, Shapefile or GeoPackage export; no tile reconstruction.

## References

- [Rasterio vector feature extraction](https://rasterio.readthedocs.io/en/stable/topics/features.html)
- [PyProj Geod area calculations](https://pyproj4.github.io/pyproj/stable/api/geod.html)
- [RFC 7946 GeoJSON specification](https://www.rfc-editor.org/rfc/rfc7946)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
