# VIIRS active fire data acquisition

Planned contribution [#3](https://github.com/leotrek/eo-toolkit/issues/3); not implemented.

- Implementation: `src/eo_toolkit/acquisition/viirs/`
- Independent tests/fixtures: `tests/unit/acquisition/viirs/`
- Examples/configuration: `examples/acquisition/viirs/`

See the [complete contribution specification](../../docs/contribution-issues/03-independent-3.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/acquisition/viirs` after implementation.
No other unfinished contribution or LeoTrek package is required.
