# Geospatial raster transformations: tests

Offline tests for [#9](https://github.com/leotrek/eo-toolkit/issues/9) with tiny
synthetic GeoTIFFs written by the private `write_tif` fixture (`conftest.py`).

```bash
python -m pytest -o addopts= tests/unit/preprocessing/transformations
```

- `test_transform_values.py`: hand-computed nearest/average results, constant and
  gradient rasters against direct Rasterio, reprojection control values,
  categorical integrity, nodata islands, uncovered areas, internal masks,
  multiple bands and metadata round trips.
- `test_transform_errors.py`: invalid grids, CRS, resolution, memory limits,
  resampling methods, nodata collisions, overwrite refusal and cleanup.
- `test_transform_bounded.py`: the memory limit reaches GDAL, reads happen in
  bounded strips and the source is never read whole.
