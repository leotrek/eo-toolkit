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
