# Development

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
pre-commit install
pytest
ruff check .
ruff format --check .
mypy src/eo_toolkit
python -m build
```

Tests need no network, GPU, credentials or external imagery. Build tooling may
fetch isolated build dependencies; after installing build requirements, an offline
build can use `python -m build --no-isolation`. Coverage outputs are terminal text
and `coverage.xml`. CI tests Python 3.11–3.14 on Linux and builds wheel/source
artifacts separately, without publishing them. Local hardware validation should
be described in a PR when device behavior changes.

Use the optional `dev` extra for developer tooling. Keep runtime dependencies
small and justify any additions, especially native libraries. Refer to
CONTRIBUTING.md for review and licensing requirements.

## Independent contribution environments

All twelve [roadmap contributions](roadmap.md) can be developed simultaneously.
Each must install, execute and test against the current foundation without any
other unfinished contribution or LeoTrek repository. The base dependencies and
existing CI remain unchanged.

Keep optional runtime dependencies in the assigned leaf implementation directory's
`requirements.txt`; keep test-only additions in `requirements-test.txt`. Commit
these files only when actual implementation needs them. Document version bounds,
licenses, installation and native-library/platform costs in the assigned contribution
page. Install only the requirements for the capability being developed:

```bash
python -m pip install -e '.[dev]'
# When supplied by the implemented contribution:
python -m pip install -r src/eo_toolkit/acquisition/sentinel2/requirements.txt
python -m pip install -r src/eo_toolkit/acquisition/sentinel2/requirements-test.txt
python -m pytest -o addopts= tests/unit/acquisition/sentinel2
```

These commands describe future contribution files; the reserved directories contain
no implementation, dependency files or tests yet. Benchmark code uses the same
strategy under `benchmarks/eo_processing/`, runs from the checkout using `python -m`,
and is deliberately outside the lightweight core wheel. No separate LeoTrek package
or editable install of another contribution is needed.

Use private fixtures or a local `conftest.py`. Current global foundation fixtures
may remain, but new contributions must not require edits to them. Optional tests
should use module-local `pytest.importorskip` for unavailable third-party packages;
in the contribution environment dependencies must be installed and tests must run
rather than skip. Base CI continues to exercise the foundation without optional
packages. Any later CI expansion for optional capability coverage is a separate
maintainer integration task, not a prerequisite for these issues. Keep optional
imports out of shared initialization files so unrelated imports keep working.

The test command above clears global coverage options to measure the assigned tests
independently. Before submitting a contribution, also run the full required checks.
Use `python -m <assigned_module>` or a local example for standalone execution;
no shared CLI changes, plugin registry or global configuration are necessary.
