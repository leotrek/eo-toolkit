<!-- eo-toolkit-roadmap:eo-roadmap-04 -->

## Background and motivation

Landsat surface reflectance and surface temperature support long-term EO analysis. Selective transfer keeps historical processing feasible on modest hardware.

## Objective

Add a STAC-based Landsat 8/9 Collection 2 Level-2 acquisition adapter with explicit product validation and selective asset download.

## Implementation requirements

- **Target:** `src/eo_toolkit/acquisition/landsat.py; reuse acquisition/download.py and acquisition/models.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
LandsatClient(stac: STACClient, *, collection: str); client.search(*, bbox, datetime, max_cloud_cover: float | None = None) -> Iterator[pystac.Item]; client.download(item: pystac.Item, destination: Path, *, assets: Sequence[str]) -> AcquisitionResult
```

- Start with Landsat 8/9 Collection 2 Level-2 surface reflectance, QA_PIXEL and surface temperature where actually available. Validate processing level and distinguish products without valid temperature; do not silently synthesize missing assets.
- Input is configured STAC items/queries; outputs are original GeoTIFF/COG files plus an acquisition manifest. Select provider asset keys explicitly and record mapping to physical bands, acquisition time, item identity and licensing.
- Preserve CRS, grid, nodata, native units and available scale/offset metadata. Do not apply reflectance or temperature scaling during download; record it for subsequent processing, including additive offsets.
- Reuse bounded streaming downloads, checksum/length validation, safe filenames, finite timeouts, bounded retries, secret redaction and temporary-file finalization from the Sentinel-2 shared helper. Keep provider configuration outside core I/O.
- **Recommended libraries/dependencies:** Reuse acquisition optional extra and shared HTTP helper; avoid a mandatory Landsat-specific SDK.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Configured Landsat 8/9 L2 products are discovered and only selected available assets are transferred.
- [ ] Manifest records radiometric scale/offset and provenance without modifying pixels.
- [ ] Unavailable temperature and unsupported product variants fail informatively.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Synthetic STAC fixtures for Landsat 8 and 9, L2SP/L2SR distinctions, missing thermal/QA assets, absent cloud cover and explicit asset order.
- Offline mocked acquisition round trip with tiny GeoTIFF bytes, preserved checksums/metadata, failed transfer cleanup, authentication failures and overwrite protection.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #1 — Required: STAC search.
- #2 — Required: shared streaming downloader and acquisition manifest contract; sensor adapter itself is not reused.

## Out of scope

Landsat 1–7, atmospheric correction, brightness-temperature conversion, QA masking, pan sharpening and provider-specific account provisioning.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [USGS Landsat Collection 2 Level-2 products](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products)
- [PySTAC Client documentation](https://pystac-client.readthedocs.io/en/stable/)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
