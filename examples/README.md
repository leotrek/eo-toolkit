# Examples

After installing the package, run `python examples/read_geotiff.py input.tif output.tif`.
Supply a local georeferenced GeoTIFF and an unused output path. This reads at most
256 × 256 pixels of band 1 and writes a matching georeferenced subset. No network,
credentials or satellite datasets are required by the toolkit tests.
