# multisensor EO data preparation

Planned contribution [#15](https://github.com/leotrek/eo-toolkit/issues/15); not implemented.

- Implementation: `src/eo_toolkit/fusion/multisensor/`
- Independent tests/fixtures: `tests/unit/fusion/multisensor/`
- Examples/configuration: `examples/fusion/multisensor/`

See the [complete contribution specification](../../docs/contribution-issues/09-independent-15.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/fusion/multisensor` after implementation.
No other unfinished contribution or LeoTrek package is required.
