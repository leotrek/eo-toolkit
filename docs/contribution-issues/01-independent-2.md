<!-- eo-toolkit-roadmap:eo-roadmap-02 -->

# Implement Sentinel-2 data acquisition

## Background and motivation

Sentinel-2 multispectral surface reflectance supports vegetation, flood and burn assessment. Selecting assets before transfer avoids unnecessary bandwidth and storage on constrained systems.

## Objective

Support configurable STAC endpoints directly through PySTAC Client; bbox or GeoJSON AOI, dates, L2A and cloud filtering, configurable bands, lazy pagination, remote COG URLs and optional streamed download. Each AcquisitionRecord owns item/sensor identity, UTC timestamp, asset hrefs, media types, CRS/grid, scale/offset, licensing and optional local paths. Use Rasterio directly for remote COG reads; the foundation local-only reader is not a remote transport.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/acquisition/sentinel2/`
- Tests and private synthetic fixtures: `tests/unit/acquisition/sentinel2/`
- Executable examples and configuration: `examples/acquisition/sentinel2/`
- API and usage documentation: `docs/contributions/acquisition-sentinel2.md`
- Optional dependencies: `src/eo_toolkit/acquisition/sentinel2/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
Sentinel2Client(endpoint: str, *, collection: str, headers=None, timeout=30); search(*, bbox=None, intersects=None, datetime: str, max_cloud_cover=None, bands=None, max_items=None) -> Iterator[AcquisitionRecord]; download(record, destination, *, bands) -> AcquisitionRecord
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Support configurable STAC endpoints directly through PySTAC Client; bbox or GeoJSON AOI, dates, L2A and cloud filtering, configurable bands, lazy pagination, remote COG URLs and optional streamed download. Each AcquisitionRecord owns item/sensor identity, UTC timestamp, asset hrefs, media types, CRS/grid, scale/offset, licensing and optional local paths. Use Rasterio directly for remote COG reads; the foundation local-only reader is not a remote transport.
- Provide endpoint/collection/asset mapping configuration and documented supported providers. Authentication is caller configuration or environment variables; never persist credentials or signed URL secrets in example manifests. Implement small private adapters in this directory, independently of Landsat.
- Accept STAC API Item Search endpoints and yield PySTAC items; expose asset hrefs, roles, media types, acquisition times and projection properties without downloading pixels. Validate server conformance; fail explicitly for unsupported search capabilities.
- Support collections, WGS84 bbox OR GeoJSON intersects, ISO-8601 instant/interval, pagination, empty results and a strict max_items cap. Preserve item IDs, source links, licenses and all source metadata.
- Use pystac-client rather than implementing STAC parsing. Retain UTC timestamp and available sensor identifiers for every result. Put pystac-client and transport dependencies in contribution-local requirements; document supported STAC versions. Make endpoint and credentials caller supplied; redact authorization and signed query parameters from errors.
- Configure finite timeouts and bounded retries/backoff for transient failures and rate limiting; do not retry invalid queries or authentication failures. Iterate pages lazily; never accumulate an entire catalog.
- Accept a caller-configured STAC collection of Sentinel-2 L2A items; select named bands such as B02/B03/B04/B08/B11/B12 and optional SCL. Document and validate the chosen provider asset-name mapping rather than assuming universal keys.
- Download advertised GeoTIFF/COG or JPEG2000 assets unchanged; return paths and a JSON-serializable manifest with item identity, UTC time, source links, license, native resolution, available scale/offset and asset checksums. Do not pass JP2 through the GeoTIFF-only I/O API.
- Preserve each asset native CRS, transform, nodata and resolution; mixed 10/20/60 m bands remain separate. Distinguish missing cloud-cover metadata from zero; document the inclusion policy.

### Download safety

Use private bounded-chunk HTTP downloads with finite timeouts, bounded retries/backoff for transient failures and rate limits, length/checksum validation when advertised, safe filenames and path containment, explicit overwrite refusal and temporary-file finalization. Clean failed transfers; redact authentication headers and signed URL query values. No shared transport contribution is required.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. PySTAC Client/PySTAC and their HTTP transport; private streaming adapters.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Support configurable STAC endpoints directly through PySTAC Client; bbox or GeoJSON AOI, dates, L2A and cloud filtering, configurable bands, lazy pagination, remote COG URLs and optional streamed download. Each AcquisitionRecord owns item/sensor identity, UTC timestamp, asset hrefs, media types, CRS/grid, scale/offset, licensing and optional local paths. Use Rasterio directly for remote COG reads; the foundation local-only reader is not a remote transport.
- [ ] Provide endpoint/collection/asset mapping configuration and documented supported providers. Authentication is caller configuration or environment variables; never persist credentials or signed URL secrets in example manifests. Implement small private adapters in this directory, independently of Landsat.
- [ ] Search yields typed items lazily with all requested filters and no asset downloads.
- [ ] Pagination honors max_items and closes transport resources.
- [ ] Invalid requests and service failures produce informative, redacted toolkit errors.
- [ ] Only requested supported assets are downloaded and source georeferencing is unmodified.
- [ ] A deterministic manifest records provenance, available radiometric metadata and paths.
- [ ] Interrupted transfers leave no apparently complete output and errors contain no secrets.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Mock STAC HTTP responses for multiple pages, GET/POST next links, filters, missing assets, malformed items, unsupported conformance and empty search.
- Assert max_items stops pagination, credentials are redacted, requests have timeouts, and 401/403/404/429/5xx and exhausted retries become toolkit exceptions. Integration tests use an in-process mock endpoint, never a public service.
- Mock L2A STAC items with mixed resolutions, missing bands/SCL, differing asset keys and absent cloud cover; reject L1C or unsupported media types explicitly.
- Mock streaming downloads, truncated content, checksum mismatch, authentication failure and existing destinations. Integration-test discovery to local assets/manifest without internet; use tiny synthetic GeoTIFFs and mocked JP2 byte payloads, not real imagery.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/acquisition/sentinel2`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/acquisition/sentinel2/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No atmospheric correction, resampling, cloud detection, SAFE extraction or format conversion.

## References

- [PySTAC Client documentation](https://pystac-client.readthedocs.io/en/stable/)
- [Copernicus Sentinel-2 product documentation](https://documentation.dataspace.copernicus.eu/Data/SentinelMissions/Sentinel2.html)
- [Copernicus Sentinel-2 L2A bands and scene classification](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
