# Geospatial feature extraction tests

Offline, deterministic tests for [#19](https://github.com/leotrek/eo-toolkit/issues/19).
Synthetic rasters live in `_feature_fixtures.py` and the local `conftest.py`.

```bash
python -m pip install -r src/eo_toolkit/postprocessing/features/requirements.txt
python -m pytest -o addopts= tests/unit/postprocessing/features
```

Without Shapely and PyProj the tests skip. See
[docs/contributions/postprocessing-features.md](../../../../docs/contributions/postprocessing-features.md).
