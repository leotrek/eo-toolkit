<!-- eo-toolkit-roadmap:eo-roadmap-03 -->

## Background and motivation

VIIRS active-fire detections provide compact observations useful to wildfire intelligence. They are point detections with thermal attributes, not thermal raster scenes, and should remain usable without a large dataframe stack.

## Objective

Implement a typed streaming NASA FIRMS VIIRS active-fire client with CSV ingestion and normalized UTC records.

## Implementation requirements

- **Target:** `src/eo_toolkit/acquisition/viirs.py; FireDetection in the same module or acquisition/models.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
FIRMSClient(map_key: str, *, timeout: float = 30); client.fetch_viirs(*, bbox: tuple[float, float, float, float], start: date, end: date, source: str) -> Iterator[FireDetection]; write_detections_csv(records: Iterable[FireDetection], destination: Path) -> None
```

- Accept supported FIRMS VIIRS source identifiers and a caller-supplied MAP_KEY; validate source, WGS84 bbox and inclusive date interval. Split requests according to documented provider date-span/availability limits, cap retries and honor rate-limit responses.
- Read FIRMS CSV incrementally using csv; preserve original source/satellite, latitude/longitude, confidence category, FRP and brightness fields/units, day/night indicator and UTC acquisition datetime. Parse HHMM as zero-padded text, including leading zeros; represent missing optional values explicitly.
- Output typed FireDetection records and an optional normalized CSV with documented schema and source provenance. Keep WGS84 lon/lat as explicit point coordinates; do not invent raster CRS, pixels or detection footprint polygons.
- Use bounded HTTP streaming, no mandatory pandas/GeoPandas. Redact MAP_KEY even when embedded in URL paths. Validate malformed rows and define fail-fast or explicit skip-with-diagnostic policy; prevent duplicates at split boundaries using a documented observation key and bounded deduplication.
- **Recommended libraries/dependencies:** Standard-library csv/datetime and the documented acquisition HTTP extra; no dataframe requirement.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Requested dates and spatial bounds are correctly represented and UTC parsing is deterministic.
- [ ] Streaming records retain source field meaning and units without treating detections as imagery.
- [ ] Secrets are redacted and date-split duplicates are handled predictably.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic CSV with midnight/leading-zero times, missing values, confidence strings, invalid coordinates, duplicate observations, malformed headers and empty responses.
- Mock source validation, chunked date queries, authentication/rate-limit failures and network timeout. Integration-test CSV round trip and UTC ordering with no API key or external service.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Raw VIIRS radiance/thermal swath download, rasterization, fire detection models, fire spread prediction and GeoJSON serialization (separate issue).

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [NASA FIRMS area API](https://firms.modaps.eosdis.nasa.gov/api/area/)
- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
