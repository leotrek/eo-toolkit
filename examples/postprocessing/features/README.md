# Geospatial feature extraction example

`extract_synthetic.py` builds a tiny synthetic flood mask GeoTIFF and extracts
it to WGS84 GeoJSON using the parameters in `config.json`. It runs offline.

```bash
python -m pip install -r src/eo_toolkit/postprocessing/features/requirements.txt
python examples/postprocessing/features/extract_synthetic.py --output-dir out
```

Expected: two features (a river with an island hole, and a flooded field), one
small pond removed by `min_area_m2`. See
[docs/contributions/postprocessing-features.md](../../../docs/contributions/postprocessing-features.md).
