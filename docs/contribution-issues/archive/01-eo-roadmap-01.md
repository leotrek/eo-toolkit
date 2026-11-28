<!-- eo-toolkit-roadmap:eo-roadmap-01 -->

## Background and motivation

A provider-independent discovery layer lets EO applications locate observations without coupling the toolkit to a cloud vendor. Lazy catalog traversal limits memory and network use on edge devices.

## Objective

Implement a small STAC API search adapter, with typed, lazy item iteration and explicit provider configuration.

## Implementation requirements

- **Target:** `src/eo_toolkit/acquisition/stac.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
STACClient(url: str, *, timeout: float = 30, headers: Mapping[str, str] | None = None); client.search(*, collections: Sequence[str], bbox: tuple[float, float, float, float] | None = None, intersects: Mapping[str, object] | None = None, datetime: str | None = None, limit: int = 100, max_items: int | None = None) -> Iterator[pystac.Item]
```

- Accept STAC API Item Search endpoints and yield PySTAC items; expose asset hrefs, roles, media types, acquisition times and projection properties without downloading pixels. Validate server conformance; fail explicitly for unsupported search capabilities.
- Support collections, WGS84 bbox OR GeoJSON intersects, ISO-8601 instant/interval, pagination, empty results and a strict max_items cap. Preserve item IDs, source links, licenses and all source metadata.
- Use pystac-client rather than implementing STAC parsing. Put pystac-client and transport dependencies in an acquisition extra; document supported STAC versions. Make endpoint and credentials caller supplied; redact authorization and signed query parameters from errors.
- Configure finite timeouts and bounded retries/backoff for transient failures and rate limiting; do not retry invalid queries or authentication failures. Iterate pages lazily; never accumulate an entire catalog.
- **Recommended libraries/dependencies:** pystac-client/PySTAC plus their HTTP transport, isolated in an acquisition optional extra.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Search yields typed items lazily with all requested filters and no asset downloads.
- [ ] Pagination honors max_items and closes transport resources.
- [ ] Invalid requests and service failures produce informative, redacted toolkit errors.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Mock STAC HTTP responses for multiple pages, GET/POST next links, filters, missing assets, malformed items, unsupported conformance and empty search.
- Assert max_items stops pagination, credentials are redacted, requests have timeouts, and 401/403/404/429/5xx and exhausted retries become toolkit exceptions. Integration tests use an in-process mock endpoint, never a public service.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- No prerequisite roadmap issue; build on the existing foundation. Related capabilities may be integrated later without blocking this contribution.

## Out of scope

Static catalog crawling, imagery downloads, provider-specific business logic, STAC server implementation, OAuth UI and a CLI acquisition command.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [PySTAC Client documentation](https://pystac-client.readthedocs.io/en/stable/)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
