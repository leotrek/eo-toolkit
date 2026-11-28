<!-- eo-toolkit-roadmap:eo-roadmap-03 -->

# Implement VIIRS active fire data acquisition

## Background and motivation

VIIRS active-fire detections provide compact observations useful to wildfire intelligence. They are point detections with thermal attributes, not thermal raster scenes, and should remain usable without a large dataframe stack.

## Objective

Support caller configuration or environment credentials and confidence/attribute filtering. FireDetection preserves latitude, longitude, UTC timestamp, satellite/sensor identifiers, confidence and FRP with units or explicit missing values.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/acquisition/viirs/`
- Tests and private synthetic fixtures: `tests/unit/acquisition/viirs/`
- Executable examples and configuration: `examples/acquisition/viirs/`
- API and usage documentation: `docs/contributions/acquisition-viirs.md`
- Optional dependencies: `src/eo_toolkit/acquisition/viirs/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
FIRMSClient(map_key: str | None = None, *, timeout=30); fetch_viirs(*, bbox, start, end, source, confidence=None, filters=None) -> Iterator[FireDetection]; write_detections_csv(records, destination) -> None; write_detections_geojson(records, destination) -> None
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Support caller configuration or environment credentials and confidence/attribute filtering. FireDetection preserves latitude, longitude, UTC timestamp, satellite/sensor identifiers, confidence and FRP with units or explicit missing values.
- Implement CSV and strict RFC 7946 GeoJSON FeatureCollection output here using standard-library csv/json. GeoJSON geometries are WGS84 Points [longitude, latitude]; no other contribution is required. Document source availability, observation latency, detection limits and that hotspots are not exact fire perimeters.
- Accept supported FIRMS VIIRS source identifiers and a caller-supplied MAP_KEY; validate source, WGS84 bbox and inclusive date interval. Split requests according to documented provider date-span/availability limits, cap retries and honor rate-limit responses.
- Read FIRMS CSV incrementally using csv; preserve original source/satellite, latitude/longitude, confidence category, FRP and brightness fields/units, day/night indicator and UTC acquisition datetime. Parse HHMM as zero-padded text, including leading zeros; represent missing optional values explicitly.
- Output typed FireDetection records and an optional normalized CSV with documented schema and source provenance. Keep WGS84 lon/lat as explicit point coordinates; do not invent raster CRS, pixels or detection footprint polygons.
- Use bounded HTTP streaming, no mandatory pandas/GeoPandas. Redact MAP_KEY even when embedded in URL paths. Validate malformed rows and define fail-fast or explicit skip-with-diagnostic policy; prevent duplicates at split boundaries using a documented observation key and bounded deduplication.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Support caller configuration or environment credentials and confidence/attribute filtering. FireDetection preserves latitude, longitude, UTC timestamp, satellite/sensor identifiers, confidence and FRP with units or explicit missing values.
- [ ] Implement CSV and strict RFC 7946 GeoJSON FeatureCollection output here using standard-library csv/json. GeoJSON geometries are WGS84 Points [longitude, latitude]; no other contribution is required. Document source availability, observation latency, detection limits and that hotspots are not exact fire perimeters.
- [ ] Requested dates and spatial bounds are correctly represented and UTC parsing is deterministic.
- [ ] Streaming records retain source field meaning and units without treating detections as imagery.
- [ ] Secrets are redacted and date-split duplicates are handled predictably.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Synthetic CSV with midnight/leading-zero times, missing values, confidence strings, invalid coordinates, duplicate observations, malformed headers and empty responses.
- Mock source validation, chunked date queries, authentication/rate-limit failures and network timeout. Integration-test CSV round trip and UTC ordering with no API key or external service.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/acquisition/viirs`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/acquisition/viirs/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No raw VIIRS swath download, fire perimeters, fire spread prediction or rasterization.

## References

- [NASA FIRMS area API](https://firms.modaps.eosdis.nasa.gov/api/area/)
- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)
- [RFC 7946 GeoJSON specification](https://www.rfc-editor.org/rfc/rfc7946)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
