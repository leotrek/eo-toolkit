# Sentinel-2 data acquisition

Planned contribution [#2](https://github.com/leotrek/eo-toolkit/issues/2); not implemented.

- Implementation: `src/eo_toolkit/acquisition/sentinel2/`
- Independent tests/fixtures: `tests/unit/acquisition/sentinel2/`
- Examples/configuration: `examples/acquisition/sentinel2/`

See the [complete contribution specification](../../docs/contribution-issues/01-independent-2.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/acquisition/sentinel2` after implementation.
No other unfinished contribution or LeoTrek package is required.
