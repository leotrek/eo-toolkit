# Coding agent instructions

- Keep this toolkit independent of proprietary LeoTrek repositories and services.
- Place raster I/O and metadata in `src/eo_toolkit/io`; keep CLI presentation separate.
- Reserved domain packages contain no algorithms until a scoped issue authorizes them.
- Do not add acquisition, tiling, masking, indices, fusion, polygonization or replay
  when working on foundational maintenance. No ML frameworks or orchestration engine.
- Use Python 3.11-compatible syntax, public API type hints, Ruff formatting and Mypy.
- Preserve CRS, affine transforms, nodata and band descriptions where applicable.
- Prefer Rasterio and NumPy primitives; use windows to bound memory allocations.
- Document dependency additions, resource costs and external source attribution.
- Add synthetic, deterministic tests for behavior changes; no network, credentials,
  GPUs, hardware assumptions or external datasets in tests.
- Run pytest, ruff check ., ruff format --check ., mypy src/eo_toolkit and
  python -m build before completion; report any checks that could not run.
- Update relevant documentation and CHANGELOG.md for public behavior changes.
- Never publish packages or claim public release approval without explicit authorization.
- All twelve roadmap contributions must be independently installable, executable
  and testable against the current foundation; no dependency on another open issue.
- Do not depend on eo-models, eo-workflows or any other LeoTrek repository/package.
- Treat assigned leaf implementation/test/example/documentation directories as
  ownership boundaries; use private fixtures and small duplicated adapters if needed.
- Use established third-party libraries directly instead of unfinished contributions.
- Isolate optional dependencies in the assigned directory's requirements.txt and
  requirements-test.txt; document installation, licensing and resource/platform costs.
- Avoid routine edits to pyproject.toml, central CLI, parent initialization, global
  configuration/fixtures and CI; keep optional imports local and the base lightweight.
- Preserve issue history; assigned, discussed or PR-linked issues require maintainer
  review before closure or material scope changes. Audit before GitHub publication.
