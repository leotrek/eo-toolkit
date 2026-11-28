# memory-efficient raster tiling and reconstruction

Planned contribution [#5](https://github.com/leotrek/eo-toolkit/issues/5); not implemented.

- Implementation: `src/eo_toolkit/preprocessing/tiling/`
- Independent tests/fixtures: `tests/unit/preprocessing/tiling/`
- Examples/configuration: `examples/preprocessing/tiling/`

See the [complete contribution specification](../../docs/contribution-issues/04-independent-5.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/preprocessing/tiling` after implementation.
No other unfinished contribution or LeoTrek package is required.
