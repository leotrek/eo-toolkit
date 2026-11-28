# EO processing performance benchmarking

Planned contribution [#23](https://github.com/leotrek/eo-toolkit/issues/23); not implemented.

- Implementation: `benchmarks/eo_processing/`
- Independent tests/fixtures: `tests/unit/benchmarks/eo_processing/`
- Examples/configuration: `examples/benchmarks/eo_processing/`

See the [complete contribution specification](../../docs/contribution-issues/12-independent-23.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/benchmarks/eo_processing` after implementation.
No other unfinished contribution or LeoTrek package is required.
