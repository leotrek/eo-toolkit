# Getting started

Install Python 3.11+ and run `python -m pip install .` from a checkout. For an
editable contributor installation use `python -m pip install -e '.[dev]'`.
Run `eo-toolkit --help` and inspect a local GeoTIFF using
`eo-toolkit inspect input.tif --format json`.

Rasterio wraps GDAL. Prefer binary wheels where available. On platforms without a
compatible wheel, install the platform's GDAL development libraries and compiler
and follow Rasterio's source installation instructions; this project does not
bundle GDAL or require a particular device. ARM64 and AMD64 share the same code,
but CI does not establish compatibility with every Jetson, Pi or flight system.

See the README API example and `examples/read_geotiff.py`. Band indices start at
1, windows use pixel coordinates, and bounds/resolution use CRS units. No source
data or credentials are included. The test suite generates its own tiny rasters.
