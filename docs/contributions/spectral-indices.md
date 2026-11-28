# spectral indices for EO imagery

Planned contribution [#11](https://github.com/leotrek/eo-toolkit/issues/11); not implemented.

- Implementation: `src/eo_toolkit/spectral/indices/`
- Independent tests/fixtures: `tests/unit/spectral/indices/`
- Examples/configuration: `examples/spectral/indices/`

See the [complete contribution specification](../../docs/contribution-issues/07-independent-11.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/spectral/indices` after implementation.
No other unfinished contribution or LeoTrek package is required.

## First contribution entry point

Start with the NDVI NumPy kernel and hand-computed tests for positive, zero and negative ratios. Next cover division by zero, nodata and integer promotion; reuse the local helper for NBR/NDMI, then add dNBR and windowed raster wrappers.

The beginner label marks these starting steps; the full contribution remains
intermediate and retains all acceptance criteria in its issue.
