# multispectral image preprocessing

Planned contribution [#6](https://github.com/leotrek/eo-toolkit/issues/6); not implemented.

- Implementation: `src/eo_toolkit/preprocessing/multispectral/`
- Independent tests/fixtures: `tests/unit/preprocessing/multispectral/`
- Examples/configuration: `examples/preprocessing/multispectral/`

See the [complete contribution specification](../../docs/contribution-issues/05-independent-6.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/preprocessing/multispectral` after implementation.
No other unfinished contribution or LeoTrek package is required.

## First contribution entry point

Start with explicit numeric band selection for a tiny three-band NumPy array, then add caller-defined ordering and hand-computed tests. Next add named-band validation, array normalization and nodata cases before the bounded-memory raster wrapper.

The beginner label marks these starting steps; the full contribution remains
intermediate and retains all acceptance criteria in its issue.
