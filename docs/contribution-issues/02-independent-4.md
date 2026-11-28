<!-- eo-toolkit-roadmap:eo-roadmap-04 -->

# Implement Landsat data acquisition

## Background and motivation

Landsat surface reflectance and surface temperature support long-term EO analysis. Selective transfer keeps historical processing feasible on modest hardware.

## Objective

Use PySTAC Client directly for configurable spatial/temporal search, pagination, cloud filtering, Landsat 8/9 optical and thermal selection. Return contribution-local AcquisitionRecord objects containing sensor, UTC acquisition time, original asset URLs, native grid and radiometric scale/offset plus optional local paths.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/acquisition/landsat/`
- Tests and private synthetic fixtures: `tests/unit/acquisition/landsat/`
- Executable examples and configuration: `examples/acquisition/landsat/`
- API and usage documentation: `docs/contributions/acquisition-landsat.md`
- Optional dependencies: `src/eo_toolkit/acquisition/landsat/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
LandsatClient(endpoint: str, *, collection: str, headers=None, timeout=30); search(*, bbox=None, intersects=None, datetime: str, max_cloud_cover=None, bands=None, max_items=None) -> Iterator[AcquisitionRecord]; download(record, destination, *, bands) -> AcquisitionRecord
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Use PySTAC Client directly for configurable spatial/temporal search, pagination, cloud filtering, Landsat 8/9 optical and thermal selection. Return contribution-local AcquisitionRecord objects containing sensor, UTC acquisition time, original asset URLs, native grid and radiometric scale/offset plus optional local paths.
- Support remote COG access using Rasterio directly and optional bounded local downloads. Provide separate optical and thermal examples, documented provider configuration and supported product levels. Implement private transport adapters locally; no Sentinel-2 imports.
- Accept STAC API Item Search endpoints and yield PySTAC items; expose asset hrefs, roles, media types, acquisition times and projection properties without downloading pixels. Validate server conformance; fail explicitly for unsupported search capabilities.
- Support collections, WGS84 bbox OR GeoJSON intersects, ISO-8601 instant/interval, pagination, empty results and a strict max_items cap. Preserve item IDs, source links, licenses and all source metadata.
- Use pystac-client rather than implementing STAC parsing. Retain UTC timestamp and available sensor identifiers for every result. Put pystac-client and transport dependencies in contribution-local requirements; document supported STAC versions. Make endpoint and credentials caller supplied; redact authorization and signed query parameters from errors.
- Configure finite timeouts and bounded retries/backoff for transient failures and rate limiting; do not retry invalid queries or authentication failures. Iterate pages lazily; never accumulate an entire catalog.
- Start with Landsat 8/9 Collection 2 Level-2 surface reflectance, QA_PIXEL and surface temperature where actually available. Validate processing level and distinguish products without valid temperature; do not silently synthesize missing assets.
- Input is configured STAC items/queries; outputs are original GeoTIFF/COG files plus an acquisition manifest. Select provider asset keys explicitly and record mapping to physical bands, acquisition time, item identity and licensing.
- Preserve CRS, grid, nodata, native units and available scale/offset metadata. Do not apply reflectance or temperature scaling during download; record it for subsequent processing, including additive offsets.

### Download safety

Use private bounded-chunk HTTP downloads with finite timeouts, bounded retries/backoff for transient failures and rate limits, length/checksum validation when advertised, safe filenames and path containment, explicit overwrite refusal and temporary-file finalization. Clean failed transfers; redact authentication headers and signed URL query values. No shared transport contribution is required.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. PySTAC Client/PySTAC and their HTTP transport; private streaming adapters.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Use PySTAC Client directly for configurable spatial/temporal search, pagination, cloud filtering, Landsat 8/9 optical and thermal selection. Return contribution-local AcquisitionRecord objects containing sensor, UTC acquisition time, original asset URLs, native grid and radiometric scale/offset plus optional local paths.
- [ ] Support remote COG access using Rasterio directly and optional bounded local downloads. Provide separate optical and thermal examples, documented provider configuration and supported product levels. Implement private transport adapters locally; no Sentinel-2 imports.
- [ ] Search yields typed items lazily with all requested filters and no asset downloads.
- [ ] Pagination honors max_items and closes transport resources.
- [ ] Invalid requests and service failures produce informative, redacted toolkit errors.
- [ ] Configured Landsat 8/9 L2 products are discovered and only selected available assets are transferred.
- [ ] Manifest records radiometric scale/offset and provenance without modifying pixels.
- [ ] Unavailable temperature and unsupported product variants fail informatively.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Mock STAC HTTP responses for multiple pages, GET/POST next links, filters, missing assets, malformed items, unsupported conformance and empty search.
- Assert max_items stops pagination, credentials are redacted, requests have timeouts, and 401/403/404/429/5xx and exhausted retries become toolkit exceptions. Integration tests use an in-process mock endpoint, never a public service.
- Synthetic STAC fixtures for Landsat 8 and 9, L2SP/L2SR distinctions, missing thermal/QA assets, absent cloud cover and explicit asset order.
- Offline mocked acquisition round trip with tiny GeoTIFF bytes, preserved checksums/metadata, failed transfer cleanup, authentication failures and overwrite protection.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/acquisition/landsat`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/acquisition/landsat/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No Landsat 1–7, radiometric conversion, atmospheric correction, QA masking or pan sharpening.

## References

- [PySTAC Client documentation](https://pystac-client.readthedocs.io/en/stable/)
- [USGS Landsat Collection 2 Level-2 products](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
