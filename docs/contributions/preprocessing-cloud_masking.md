# cloud and cloud-shadow masking

Planned contribution [#8](https://github.com/leotrek/eo-toolkit/issues/8); not implemented.

- Implementation: `src/eo_toolkit/preprocessing/cloud_masking/`
- Independent tests/fixtures: `tests/unit/preprocessing/cloud_masking/`
- Examples/configuration: `examples/preprocessing/cloud_masking/`

See the [complete contribution specification](../../docs/contribution-issues/06-independent-8.md) and
[shared conventions](../architecture.md). Contributor documentation belongs here.

Install `python -m pip install -e ".[dev]"`; install this contribution’s local
`requirements.txt` and `requirements-test.txt` only when present. Run
`python -m pytest -o addopts= tests/unit/preprocessing/cloud_masking` after implementation.
No other unfinished contribution or LeoTrek package is required.
