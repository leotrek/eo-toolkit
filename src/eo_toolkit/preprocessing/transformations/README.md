# Geospatial raster transformations

Implementation of [#9](https://github.com/leotrek/eo-toolkit/issues/9): resampling,
reprojection and reference-grid alignment of local GeoTIFFs with Rasterio/GDAL.

- `transform.py`: public `transform_raster` API and request validation.
- `_warp.py`: private bounded warp helper (strip-wise GDAL warped VRT with an
  alpha band; the source is never read into NumPy).

No optional dependencies: only the base Rasterio and NumPy are used.
See [docs/contributions/preprocessing-transformations.md](../../../../docs/contributions/preprocessing-transformations.md).
