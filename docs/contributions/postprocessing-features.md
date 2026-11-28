# geospatial feature extraction

Planned contribution [#19](https://github.com/leotrek/eo-toolkit/issues/19); not implemented.

- Implementation: `src/eo_toolkit/postprocessing/features/`
- Independent tests/fixtures: `tests/unit/postprocessing/features/`
- Examples/configuration: `examples/postprocessing/features/`

See the [complete contribution specification](../../docs/contribution-issues/10-independent-19.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/postprocessing/features` after implementation.
No other unfinished contribution or LeoTrek package is required.
