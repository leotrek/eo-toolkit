# historical EO data replay

Planned contribution [#22](https://github.com/leotrek/eo-toolkit/issues/22); not implemented.

- Implementation: `src/eo_toolkit/replay/historical/`
- Independent tests/fixtures: `tests/unit/replay/historical/`
- Examples/configuration: `examples/replay/historical/`

See the [complete contribution specification](../../docs/contribution-issues/11-independent-22.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/replay/historical` after implementation.
No other unfinished contribution or LeoTrek package is required.
