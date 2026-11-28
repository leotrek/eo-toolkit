<!-- eo-toolkit-roadmap:eo-roadmap-05 -->

# Implement memory-efficient raster tiling and reconstruction

## Background and motivation

Bounded tile processing makes large optical and thermal rasters manageable on edge and space computers. Stable pixel locations also enable later reconstruction. Window processing needs a reliable way to put derived tiles back on their original grid. Reconstruction must handle overlaps and invalid pixels without allocating the full result.

## Objective

Deliver tiling AND reconstruction in this one contribution. RasterTile owns its data, subset metadata, unique tile ID, original Window, source grid identity and selected band order; define its local dataclass and serialization.

This is planned functionality; only the existing raster foundation is implemented.

## Implementation location

- Implementation: `src/eo_toolkit/preprocessing/tiling/`
- Tests and private synthetic fixtures: `tests/unit/preprocessing/tiling/`
- Executable examples and configuration: `examples/preprocessing/tiling/`
- API and usage documentation: `docs/contributions/preprocessing-tiling.md`
- Optional dependencies: `src/eo_toolkit/preprocessing/tiling/requirements.txt` and development-only `requirements-test.txt` when needed.

## Technical requirements

### Proposed public Python API

```python
iter_tiles(path, *, tile_size: tuple[int, int], overlap=(0, 0), bands=None) -> Iterator[RasterTile]; reconstruct_tiles(tiles: Iterable[RasterTile], destination, *, target: RasterMetadata, aggregation="error", categorical=False) -> RasterMetadata
```

Types such as AcquisitionRecord, RasterTile and Observation are contribution-local
typed records to implement in the assigned directory, not missing shared interfaces.
The signatures above are design sketches; replace placeholder annotations with
complete Python 3.11-compatible public types and document defaults.

### Functionality, inputs and outputs

- Deliver tiling AND reconstruction in this one contribution. RasterTile owns its data, subset metadata, unique tile ID, original Window, source grid identity and selected band order; define its local dataclass and serialization.
- Implement incremental reconstruction for categorical segmentation and continuous maps. Support explicit error/first/last overlap policies and valid-pixel mean for continuous outputs; categorical data must never be averaged. Document uncovered pixels, duplicate/missing tiles, output dtype/nodata and temporary accumulator disk costs. Round-trip overlapping and boundary tiles without loading the full source or accumulating all tiles. Evaluate memory with synthetic sizes and instrumented reads, without invented hardware numbers.
- Define tile_size and overlap as (height, width) in pixels. Traverse row-major with stride tile_size - overlap; clip boundary tiles to source extent, without implicit padding. Validate positive sizes and 0 <= overlap < tile_size on both axes.
- Input local GeoTIFF; output one band-first NumPy tile plus RasterMetadata and source Window at a time. Reuse io read/metadata primitives, but keep a dataset open across iteration rather than reopening for every tile. Close resources on exhaustion, errors and explicit generator close.
- Record stable source CRS/transform/dimensions and requested band order for reconstruction, with a lightweight grid identity that excludes credentials. Preserve nodata and band descriptions and update tile transform, bounds and dimensions.
- Never materialize all tiles or a full raster. Document peak tile allocation and underlying GDAL block-cache effects; retaining yielded tiles is the caller responsibility.
- Input lazy RasterTile objects from tiling (including source Window/grid identity), with possibly processed data and matching tile metadata. Output local GeoTIFF on the explicit target grid, whose count/dtype/nodata describe the derived product.
- Validate each tile integer window, shape, CRS, affine relationship and source grid identity. Support clipped edges, shuffled input order and explicit first/last valid-pixel precedence; overlap=error rejects multiply covered valid pixels. Default never invents averaging.
- Leave gaps as target nodata and return/report missing coverage. Tile nodata must not erase valid pixels under first/last policies. Require representable target nodata when gaps are possible and reject inconsistent dtype/band semantics.
- Use Rasterio window writes; do not collect tiles or allocate a whole output array. For overlap/coverage accounting use a bounded-memory window strategy or disk-backed occupancy raster, documenting disk usage, cleanup and failure/partial-output behavior.

### Formats, geospatial conventions, resources and errors

Use established third-party open-source libraries directly. Existing NumPy/Rasterio and Python standard library; no new runtime dependencies expected. Any justified additions belong in contribution-local requirements.

Use the already implemented [foundation contract](https://github.com/leotrek/eo-toolkit/blob/main/docs/architecture.md). Arrays are `(bands, rows, columns)`; raster band numbers are 1-based in caller order. Pixel windows are `(col_off, row_off, width, height)`; bounds are `(left, bottom, right, top)` in the declared CRS. Catalog bboxes and GeoJSON use WGS84 longitude/latitude. `True` in a valid-pixel mask means usable; NumPy masked-array `True` means invalid. Preserve CRS, affine, nodata and descriptions, and carry sensor/time/scale/offset in local provenance records. The shared reader is local GeoTIFF only; use Rasterio/PySTAC directly for remote COGs or other advertised formats.

Bound pixel allocations with windows/iterators or dataset-band warps and document peak array, GDAL cache and temporary disk costs. Geometry complexity and manifest sorting costs must be documented where applicable. Use existing toolkit exceptions for invalid inputs/metadata, unsupported formats and processing failures; add domain exceptions locally only when justified. Close resources on error/early stop, define overwrite/partial-output policy, redact credentials and make invalid/empty/all-nodata behavior explicit. Do not alter source data.

## Acceptance criteria

- [ ] Deliver tiling AND reconstruction in this one contribution. RasterTile owns its data, subset metadata, unique tile ID, original Window, source grid identity and selected band order; define its local dataclass and serialization.
- [ ] Implement incremental reconstruction for categorical segmentation and continuous maps. Support explicit error/first/last overlap policies and valid-pixel mean for continuous outputs; categorical data must never be averaged. Document uncovered pixels, duplicate/missing tiles, output dtype/nodata and temporary accumulator disk costs. Round-trip overlapping and boundary tiles without loading the full source or accumulating all tiles. Evaluate memory with synthetic sizes and instrumented reads, without invented hardware numbers.
- [ ] Every source pixel is covered and each tile transform equals the source window transform.
- [ ] Iterator reads no complete image and does not retain previous pixel arrays.
- [ ] Clipped edge behavior, overlap and generator lifecycle are tested.
- [ ] Non-overlapping complete reconstruction equals the original source values and grid.
- [ ] Overlap and gap policies are deterministic, explicit and tested.
- [ ] Neither tiles nor output occupancy are accumulated in full RAM.
- [ ] Public API, configuration, examples and limitations are documented with input/output schemas and reproducible commands.
- [ ] Assigned tests run offline in isolation, including edge cases and error paths, without another contribution installed.
- [ ] No imports from another unfinished domain contribution or any other LeoTrek package; no mandatory new base dependency.
- [ ] Existing foundation tests and public APIs remain compatible; pytest, Ruff lint/format, Mypy and package build pass.

## Testing requirements

- Tiny odd-sized multi-band raster with exact and clipped boundaries, overlap, tiles larger than image, single pixel and rotated transform.
- Assert complete coverage and deterministic windows; record read calls to ensure window-bounded requests. Verify early-close cleanup, band descriptions, nodata and invalid tile settings. Integrate tile writes and reads including reconstruction.
- Round-trip synthetic odd-sized, rotated multi-band rasters through non-overlap tiling and reconstruction; exact values/grid/nodata/descriptions must survive.
- Exercise clipped/shuffled/duplicate/overlapping/missing tiles, first/last nodata precedence, invalid grid identity and early generator failure. Instrument bounded pixel/occupancy allocation and temporary-file cleanup.
- Generate deterministic tiny synthetic fixtures in this test directory; mock every external service. No internet, API credentials, external imagery, specialized hardware or real sleeps in standard tests. Assert shape, band order, CRS, affine, nodata and descriptions for all raster outputs. Test empty, all-invalid, malformed and incompatible inputs.
- Add tests for every functionality and measurable acceptance requirement above; tests of formulas use hand-computed expected values. Do not assert hardware timing thresholds.

Run independently: `python -m pytest -o addopts= tests/unit/preprocessing/tiling`.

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
- Install base/dev tooling with `python -m pip install -e ".[dev]"`, then `python -m pip install -r src/eo_toolkit/preprocessing/tiling/requirements.txt` if present (and its requirements-test.txt for tests). This capability ships inside eo-toolkit; no separate LeoTrek package is required.

## Out of scope

ML training/architectures, model optimization or inference backends, distributed execution, orchestration, satellite scheduling, orbital/network simulation and proprietary integrations. Other contributions’ public APIs and central CLI integration are not prerequisites.

No image pyramids, augmentation, inference or distributed workers.

## References

- [Rasterio windowed reading and writing](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

Official sources checked on 2026-11-28; revisit provider policies when implementing.
