# Landsat data acquisition

Planned contribution [#4](https://github.com/leotrek/eo-toolkit/issues/4); not implemented.

- Implementation: `src/eo_toolkit/acquisition/landsat/`
- Independent tests/fixtures: `tests/unit/acquisition/landsat/`
- Examples/configuration: `examples/acquisition/landsat/`

See the [complete contribution specification](../../docs/contribution-issues/02-independent-4.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/acquisition/landsat` after implementation.
No other unfinished contribution or LeoTrek package is required.
