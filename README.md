# eo-toolkit

A lightweight Python toolkit for Earth Observation (EO) data processing, maintained
by LeoTrek AI GmbH. It is independent of LeoTrek's proprietary platform,
repositories and infrastructure.

Satellite wildfire intelligence motivates the initial foundation. The architecture
also accommodates future flood, maritime and vegetation monitoring applications.
Cloud, edge and space environments have different memory and compute limits;
windowed raster access lets callers bound allocations on devices such as Raspberry
Pi and NVIDIA Jetson without requiring an ML runtime.

## Implemented

- Local GeoTIFF opening, full reads, ordered band selection and integer window reads.
- Georeferenced NumPy array writes with explicit shape and dtype validation.
- Immutable raster metadata, including CRS, affine transform, bounds, resolution,
  dimensions, dtype, nodata and band descriptions; strict JSON serialization.
- Header-only CLI inspection and a common exception hierarchy.

Acquisition, preprocessing, spectral processing, fusion, postprocessing and replay
are reserved namespaces. They contain no processing algorithms yet.

## Installation

Python 3.11 or newer is required:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

Runtime dependencies are NumPy, Rasterio, Affine and Typer. ARM64 and AMD64 use the same
Python code; availability of Rasterio/GDAL wheels depends on the operating system
and Python version. See [getting started](docs/getting-started.md) for native builds.
Hardware-specific validation remains future work.

## Python API

```python
from rasterio.windows import Window
from eo_toolkit.io import read_metadata, read_geotiff, write_geotiff

metadata = read_metadata("input.tif")  # headers only
print(metadata.to_dict())
pixels, subset = read_geotiff("input.tif", bands=[1], window=Window(0, 0, 64, 64))
write_geotiff("subset.tif", pixels, subset)
```

Bands are 1-based and output arrays have shape `(bands, rows, columns)`. Windows
must fit inside the source. Returned metadata follows the selected grid and bands.
`masked=True` uses Rasterio validity masks. Fill masked arrays explicitly before
writing. Outputs require a CRS and cannot overwrite an existing file. Arbitrary
source tags, color tables and internal masks are outside the modeled metadata.
Full reads allocate the selected image; prefer windows for large datasets.
See [the runnable example](examples/read_geotiff.py).

## CLI

```bash
eo-toolkit --help
eo-toolkit --version
eo-toolkit inspect input.tif
eo-toolkit inspect input.tif --format json
```

Inspection reads headers only. Exit codes: 0 success, 2 invalid input, selection,
metadata or command usage, 1 geospatial processing failure.

## Repository

```text
src/eo_toolkit/   public package and reserved domain namespaces
  io/            GeoTIFF utilities and typed metadata
  cli.py         Typer interface
  exceptions.py  common errors
tests/unit/      synthetic raster and metadata tests
tests/integration/ CLI tests
examples/        runnable examples
docs/            architecture, development, onboarding and roadmap
.github/         CI, build workflow and contribution templates
```

## Contributing and roadmap

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [development](docs/development.md).
Discuss an issue before substantial work. Contributions need tests, public API
types, documentation and source attribution where applicable.

The [roadmap](docs/roadmap.md) separates this foundation from future public issue
work: acquisition (Sentinel-2, Landsat and VIIRS), tiling/reconstruction, cloud masking,
spectral indices, multisensor fusion, polygonization and replay. None is currently
implemented. All twelve contributions are independent and may progress simultaneously;
no issue depends on another unfinished contribution, eo-models, eo-workflows or
any other LeoTrek repository. Assigned leaf directories own their implementation,
tests/fixtures, examples and documentation. Use existing foundation utilities and
established third-party libraries directly. Optional dependencies stay in local
requirements files; see [development](docs/development.md) for isolated installation
and testing commands. No orchestration, model training or distributed runtime is planned
in this initial scope.

## License and release status

Prepared for Apache License 2.0; see [LICENSE](LICENSE). Public release requires
approval by LeoTrek AI GmbH. No PyPI publishing workflow is configured.
