# Independence and foundation review

Reviewed on 2026-11-28 before GitHub consolidation. These are implementation scopes,
not claims that planned algorithms have been implemented or executed.

## Existing foundation preserved

Inspected every Python module, current APIs, tests, dependency groups, README,
CONTRIBUTING, AGENTS, architecture/development/onboarding docs, templates and both
GitHub Actions workflows. The clean initial checkout contains local GeoTIFF I/O,
1-based band selection, integer windows, immutable metadata with CRS/affine,
nodata, bounds/resolution/dimensions/descriptions and strict JSON, exceptions and
header-only CLI. Existing synthetic tests verify these contracts. No minimal
shared API is missing for these scopes. No Python source in `src/eo_toolkit`, base
dependencies, public exports or workflows was changed; only reserved leaf README
boundaries were added there. No breaking API changes were introduced.

The foundation deliberately lacks remote acquisition, incremental output writers,
calibration fields, a shared observation schema and domain algorithms. These do
not block contributors: use Rasterio/PySTAC directly for remote reads and window
writes and define small local records/sidecars for sensor/time/radiometry. The
architecture page documents mask polarity, grid conventions and metadata limits.

## Scope-by-scope audit

For every row the answer to all nine questions is **yes**: a contributor can start
now; no other open issue is required; tests and execution can be independent; the
scope produces a complete reusable capability; needed shared interfaces already
exist or third-party primitives are available; ownership is explicit; simultaneous
development is possible; no other LeoTrek repository is required.

| Retained issue | Complete capability and available primitives | Ownership suffix (implementation/tests/examples) |
| --- | --- | --- |
| [#2](https://github.com/leotrek/eo-toolkit/issues/2) | Sentinel-2 search, remote assets and downloads; direct PySTAC Client/Rasterio and private streaming adapter | `acquisition/sentinel2` |
| [#4](https://github.com/leotrek/eo-toolkit/issues/4) | Landsat optical/thermal search and downloads; direct PySTAC Client/Rasterio and its own adapter | `acquisition/landsat` |
| [#3](https://github.com/leotrek/eo-toolkit/issues/3) | FIRMS VIIRS observations and CSV/point GeoJSON; HTTP, csv/json/datetime | `acquisition/viirs` |
| [#5](https://github.com/leotrek/eo-toolkit/issues/5) | Tiles plus reconstruction/aggregation; Rasterio windows, local tile dataclass and disk-backed accumulators | `preprocessing/tiling` |
| [#6](https://github.com/leotrek/eo-toolkit/issues/6) | Band selection, calibration, normalization and clipping; NumPy and local window/statistics passes | `preprocessing/multispectral` |
| [#8](https://github.com/leotrek/eo-toolkit/issues/8) | Cloud/shadow/valid masks and coverage; NumPy plus direct Rasterio nearest alignment | `preprocessing/cloud_masking` |
| [#11](https://github.com/leotrek/eo-toolkit/issues/11) | All four indices; local normalized-difference helper, NumPy and existing I/O; reject unaligned dNBR rasters | `spectral/indices` |
| [#9](https://github.com/leotrek/eo-toolkit/issues/9) | Resampling, reprojection and grid alignment; Rasterio/GDAL warps | `preprocessing/transformations` |
| [#15](https://github.com/leotrek/eo-toolkit/issues/15) | Temporal matching, direct spatial alignment and stacking; local observation records, datetime, Rasterio/NumPy | `fusion/multisensor` |
| [#19](https://github.com/leotrek/eo-toolkit/issues/19) | Polygonization, geometry validation/repair, area and WGS84 GeoJSON; Rasterio, Shapely/PyProj, json | `postprocessing/features` |
| [#22](https://github.com/leotrek/eo-toolkit/issues/22) | CSV/JSON manifest loading, deterministic sorting and paced/step replay; standard library, controllable clock | `replay/historical` |
| [#23](https://github.com/leotrek/eo-toolkit/issues/23) | Synthetic workloads and timing/memory/CPU reports; existing NumPy/Rasterio, standard library, optional psutil | `eo_processing` (benchmark) |

Source suffixes are under `src/eo_toolkit`, tests under `tests/unit` and examples
under `examples`. Benchmark source is `benchmarks/eo_processing`, tests are
`tests/unit/benchmarks/eo_processing` and examples are `examples/benchmarks/eo_processing`.
Every issue also owns its own page under `docs/contributions` and specifies local
requirements files, typed input/output schemas, acceptance criteria, deterministic
fixtures, edge cases and usage documentation. The manifest records exact paths.

The initial benchmark depends only on existing third-party operations, never future
toolkit algorithms. No hardware measurements are supplied or claimed. Geometry
complexity, replay sorting and GDAL caching are explicit resource limitations.

## GitHub history and consolidation

Authenticated CLI access was verified for `keniack` with repository ADMIN permission.
All 23 issues, labels, milestones, discussions, all-state PR list and per-issue
timelines were inspected. The initial 23 issues had no assignees or comments; there
were no pull requests. The publisher repeats contributor/PR checks before applying
changes, and records verified results in `audit.json` and `published.json`.

Superseded mapping: #1 → #2/#4; #7 → #6; #10 → #9; #12/#13/#14 → #11;
#16/#17 → #15; #18 → #5; #20/#21 → #19. Original issue bodies and discussions
remain on GitHub, with consolidation comments and `not_planned` closure reasons.
Historical draft files are retained in `archive/`. No issue is deleted.

Six existing open version milestones are renamed in place, preserving identity;
one transformations category is added. The seven categories run concurrently.
Labels are reused; full-scope difficulty is intermediate/advanced. Issues #6 and
#11 additionally carry beginner labels for documented first-contribution entry steps.
Good-first-issue labels are not applied to these comprehensive scopes. Historical closed milestones are retained.

## Architectural decisions and limits

- Separate leaf ownership and local optional requirements avoid shared pyproject,
  CLI, global fixtures, parent exports, workflows or registry edits.
- Optional modules must import dependencies locally and unrelated imports work
  without them. Assigned tests must execute in their own environment; base CI may
  skip optional tests if dependencies are absent. Later optional CI matrices are
  maintainer integration work, not blocking contributions.
- Interoperability uses GeoTIFF/COG, NumPy plus explicit metadata, STAC, CSV/JSON
  manifests and RFC 7946 GeoJSON, without eo-models, eo-workflows or other LeoTrek
  packages/services. The current base dependency list is unchanged.
- Live-service support and hardware performance require future opt-in validation;
  tests must remain offline, synthetic and hardware-independent.
- No domain functionality was implemented. Source changes remain in the local
  checkout for normal review/merge; updating issues does not publish repository files.
- GitHub edits are not transactional; review remote state after a partial failure
  and use a single publisher. The default invocation is read-only; `--apply`
  reconciles titles/bodies/labels/milestones and verifies closure/comments.

## Verified validation results

- `pytest`: 43 passed, 95% foundation coverage; five existing Affine pending-deprecation warnings.
- `ruff check .` and `ruff format --check .`: passed.
- `mypy src/eo_toolkit`: passed, twelve source files.
- `python -m build`: source distribution and wheel built successfully. The final sandboxed attempt could not resolve PyPI; the required retry with network permission succeeded. No packages published.
- `git diff --check`: passed.
- A second authenticated `--apply` run completed verification without any remote edits, new comments or repeated closures, confirming idempotency.
- All twelve specifications contain every required section, have no open-issue dependencies and resolve to distinct existing local ownership/documentation paths.
- GitHub: exactly twelve open roadmap contributions and eleven verified `not_planned` closures with replacement comments; no maintainer-review cases or missing GitHub permissions.

## Final labels and thematic milestones

Existing enhancement/help-wanted, technical-area, sensor/domain and constrained-computing labels were reused. Beginner is assigned to #6 and #11 for guided entry steps while intermediate continues to describe their complete scopes. Good-first-issue labels were removed from retained expanded scopes.

| Issue | Milestone | Labels |
| --- | --- | --- |
| [#2](https://github.com/leotrek/eo-toolkit/issues/2) | EO Data Acquisition | enhancement, help wanted, acquisition, earth-observation, sentinel-2, optical, advanced |
| [#4](https://github.com/leotrek/eo-toolkit/issues/4) | EO Data Acquisition | enhancement, help wanted, acquisition, earth-observation, landsat, optical, thermal, advanced |
| [#3](https://github.com/leotrek/eo-toolkit/issues/3) | EO Data Acquisition | enhancement, help wanted, acquisition, earth-observation, wildfire, thermal, intermediate |
| [#5](https://github.com/leotrek/eo-toolkit/issues/5) | EO Preprocessing | enhancement, help wanted, preprocessing, postprocessing, geospatial, earth-observation, edge-computing, space-computing, advanced |
| [#6](https://github.com/leotrek/eo-toolkit/issues/6) | EO Preprocessing | enhancement, help wanted, preprocessing, earth-observation, optical, thermal, edge-computing, intermediate, beginner |
| [#8](https://github.com/leotrek/eo-toolkit/issues/8) | EO Preprocessing | enhancement, help wanted, preprocessing, earth-observation, wildfire, sentinel-2, optical, intermediate |
| [#11](https://github.com/leotrek/eo-toolkit/issues/11) | Spectral Analysis | enhancement, help wanted, spectral-indices, earth-observation, wildfire, optical, intermediate, beginner |
| [#9](https://github.com/leotrek/eo-toolkit/issues/9) | Geospatial Transformations | enhancement, help wanted, preprocessing, geospatial, earth-observation, optical, thermal, edge-computing, advanced |
| [#15](https://github.com/leotrek/eo-toolkit/issues/15) | Multisensor Data Preparation | enhancement, help wanted, data-fusion, geospatial, earth-observation, optical, thermal, advanced |
| [#19](https://github.com/leotrek/eo-toolkit/issues/19) | Geospatial Products | enhancement, help wanted, postprocessing, geospatial, earth-observation, wildfire, advanced |
| [#22](https://github.com/leotrek/eo-toolkit/issues/22) | Data Replay and Benchmarking | enhancement, help wanted, simulation, validation, earth-observation, edge-computing, space-computing, advanced |
| [#23](https://github.com/leotrek/eo-toolkit/issues/23) | Data Replay and Benchmarking | enhancement, help wanted, testing, benchmark, validation, earth-observation, edge-computing, space-computing, advanced |
