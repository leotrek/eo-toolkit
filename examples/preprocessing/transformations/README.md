# Geospatial raster transformations: example

Offline example for [#9](https://github.com/leotrek/eo-toolkit/issues/9). It creates
tiny synthetic rasters, then resamples, reprojects and aligns them with
`eo_toolkit.preprocessing.transformations.transform_raster`.

```bash
python -m pip install -e ".[dev]"   # no extra requirements for this contribution
python examples/preprocessing/transformations/transform_synthetic.py --output-dir out
```

| File | What it is |
| --- | --- |
| `transform_synthetic.py` | Writes the inputs, runs the three transformations, prints each output's metadata as JSON |
| `config.json` | Resolution, CRS, resampling methods and the warp memory limit |

See [the documentation](../../../docs/contributions/preprocessing-transformations.md)
for the full API, failure policy and limitations.
