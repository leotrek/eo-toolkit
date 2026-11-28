<!-- eo-toolkit-roadmap:eo-roadmap-02 -->

## Background and motivation

Sentinel-2 multispectral surface reflectance supports vegetation, flood and burn assessment. Selecting assets before transfer avoids unnecessary bandwidth and storage on constrained systems.

## Objective

Add a Sentinel-2 L2A adapter for STAC discovery and selective download of original assets.

## Implementation requirements

- **Target:** `src/eo_toolkit/acquisition/sentinel2.py; reusable download/result types in acquisition/download.py and acquisition/models.py`.
- **Expected Python API** (typed contract; minor naming refinements may be discussed before implementation):

```python
Sentinel2Client(stac: STACClient, *, collection: str); client.search(*, bbox, datetime, max_cloud_cover: float | None = None) -> Iterator[pystac.Item]; client.download(item: pystac.Item, destination: Path, *, bands: Sequence[str], include_scl: bool = False) -> AcquisitionResult
```

- Accept a caller-configured STAC collection of Sentinel-2 L2A items; select named bands such as B02/B03/B04/B08/B11/B12 and optional SCL. Document and validate the chosen provider asset-name mapping rather than assuming universal keys.
- Download advertised GeoTIFF/COG or JPEG2000 assets unchanged; return paths and a JSON-serializable manifest with item identity, UTC time, source links, license, native resolution, available scale/offset and asset checksums. Do not pass JP2 through the GeoTIFF-only I/O API.
- Preserve each asset native CRS, transform, nodata and resolution; mixed 10/20/60 m bands remain separate. Distinguish missing cloud-cover metadata from zero; document the inclusion policy.
- Stream HTTP downloads in bounded chunks to temporary sibling files, verify advertised length/checksum where available, and atomically finalize. Refuse accidental overwrites/path traversal, sanitize filenames, support explicit authentication/timeouts/retries, redact secrets and clean incomplete transfers. Share this download utility with Landsat.
- **Recommended libraries/dependencies:** Reuse acquisition extra and streaming HTTP transport; no mandatory sensor SDK or ML dependencies.
- **Errors:** use `InvalidEOInputError` for invalid selections/inputs, `UnsupportedDataFormatError` for unsupported formats, `InvalidRasterMetadataError` for inconsistent spatial metadata, and `GeospatialProcessingError` for processing/transport failures, from `eo_toolkit.exceptions`. Preserve exception causes; errors must identify the failed operation without exposing secrets.
- **Architecture contract:** existing `eo_toolkit.io` provides `open_geotiff`, `metadata_from_dataset`, `read_metadata`, `read_geotiff` and `write_geotiff`. `read_geotiff` returns `(band_first_array, RasterMetadata)` and accepts 1-based `bands`, integer `window` and `masked`. `RasterMetadata` is frozen and stores CRS, affine transform, width/height/count, dtype, nodata and optional band descriptions; bounds/resolution are derived, and `to_dict()` is strict-JSON-compatible. It stores no pixels, timestamps or arbitrary tags. Use separate typed records/sidecars for extra provenance. The current writer requires a CRS, rejects masked arrays and existing output paths; fill invalid data explicitly with output nodata. Do not silently broaden core I/O to non-GeoTIFF formats.
- Keep public APIs typed and documented for Python 3.11+, portable across ARM64/AMD64. Any additional dependency belongs in a documented optional extra where feasible. No proprietary LeoTrek components or mandatory ML frameworks.

## Acceptance criteria

- [ ] Only requested supported assets are downloaded and source georeferencing is unmodified.
- [ ] A deterministic manifest records provenance, available radiometric metadata and paths.
- [ ] Interrupted transfers leave no apparently complete output and errors contain no secrets.
- [ ] Public exports, error paths, metadata/nodata behavior and memory assumptions are documented and covered by reproducible tests.
- [ ] `pytest`, `ruff check .`, `ruff format --check .`, `mypy src/eo_toolkit`, and `python -m build` pass; no unrelated capability is implemented.

## Testing requirements

- Mock L2A STAC items with mixed resolutions, missing bands/SCL, differing asset keys and absent cloud cover; reject L1C or unsupported media types explicitly.
- Mock streaming downloads, truncated content, checksum mismatch, authentication failure and existing destinations. Integration-test discovery to local assets/manifest without internet; use tiny synthetic GeoTIFFs and mocked JP2 byte payloads, not real imagery.
- Add focused tests under `tests/unit/` and an offline API/file-flow test under `tests/integration/` as appropriate. Generate fixtures at runtime; no external imagery, internet, credentials, GPUs or LeoTrek infrastructure. Use mocks for service boundaries and controlled failure injection. Verify arrays and source immutability where applicable, not only file existence.

## Documentation requirements

- Add public API docstrings describing parameters, return shapes/types, validity semantics, errors and resource lifecycle.
- Add a runnable minimal usage example and a focused `docs/` guide or section. Explain supported input/output formats, units, provenance, assumptions, memory costs and limitations; distinguish implemented behavior from plans.
- Update public exports, README/roadmap as appropriate and CHANGELOG.md. Document optional installation extras and attribute external algorithms/datasets with licenses and sources. Do not add a CLI command unless separately agreed.

## Dependencies

- #1 — Required: reuse generic STAC search.

## Out of scope

Atmospheric correction, resampling, cloud masking, SAFE archive extraction, format conversion and proprietary catalog integration.

No orchestration engine, training framework, distributed runtime, satellite scheduler or proprietary platform integration.

## References

- [Copernicus Sentinel-2 product documentation](https://documentation.dataspace.copernicus.eu/Data/SentinelMissions/Sentinel2.html)
- [PySTAC Client documentation](https://pystac-client.readthedocs.io/en/stable/)
- [Copernicus Sentinel-2 L2A bands and scene classification](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html)

References were opened and checked while preparing this issue on 2026-11-28. They describe external standards/libraries; their service availability and product policies may change.
