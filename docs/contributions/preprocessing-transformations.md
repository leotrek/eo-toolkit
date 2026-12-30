# Geospatial raster transformations

Contribution [#9](https://github.com/leotrek/eo-toolkit/issues/9): resampling,
reprojection and reference-grid alignment of local GeoTIFFs, delegated to
Rasterio/GDAL.

- Implementation: `src/eo_toolkit/preprocessing/transformations/`
- Tests and private synthetic fixtures: `tests/unit/preprocessing/transformations/`
- Example and configuration: `examples/preprocessing/transformations/`

See the [contribution specification](../contribution-issues/08-independent-9.md)
and the [shared conventions](../architecture.md).

## Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

No optional dependencies and no `requirements.txt`: the contribution uses only
the base Rasterio (GDAL), NumPy and Affine. Importing `eo_toolkit` or any other
subpackage does not import this one.

## Public API

All names are importable from `eo_toolkit.preprocessing.transformations`.

### `transform_raster(source, destination, *, resampling, target=None, dst_crs=None, resolution=None, categorical=False, dst_nodata=None, warp_mem_limit_mb=64) -> RasterMetadata`

Warps every band of a local GeoTIFF onto a new grid and writes a new GeoTIFF.
Returns the written file's `RasterMetadata` (read back from disk).

| Parameter | Type | Meaning |
| --- | --- | --- |
| `source` | `str \| PathLike` | Local GeoTIFF with a CRS and a north-up (unrotated) grid. |
| `destination` | `str \| PathLike` | New GeoTIFF path. Must not exist; its folder must exist. |
| `resampling` | `rasterio.enums.Resampling` | **Required.** `nearest`, `bilinear`, `cubic` or `average`. |
| `target` | `RasterMetadata \| None` | Explicit reference grid: its CRS, transform, width and height are used; count, dtype and nodata are ignored. |
| `dst_crs` | `CRS \| str \| int \| None` | Destination CRS (anything `CRS.from_user_input` accepts). With `target`, allowed only if equal to `target.crs`. |
| `resolution` | `float \| (x, y) \| None` | Destination pixel size in destination CRS units. Not allowed with `target`. |
| `categorical` | `bool` | Class rasters: nearest only, integer dtype only, never creates new class values. |
| `dst_nodata` | `float \| int \| None` | Destination nodata for nearest output (see below). |
| `warp_mem_limit_mb` | `int` | Positive memory budget in MiB for GDAL's warp and for each output strip. |

Grid definition (exactly one way):

- **Reference grid** (`target`): align to another raster's grid, for example
  `target=read_metadata("reference.tif")`.
- **Computed grid** (`dst_crs` and/or `resolution`): computed with
  `rasterio.warp.calculate_default_transform` from the source footprint.
  `resolution` alone resamples in the source CRS; `dst_crs` alone reprojects at
  GDAL's suggested resolution.

Giving none of `target`, `dst_crs` and `resolution`, or `target` together with
`resolution`, is an error.

`SUPPORTED_RESAMPLING` lists the four accepted methods. `CONTINUOUS_DTYPE` is
`"float32"`.

## Output schema

| Property | Nearest | Bilinear, cubic, average |
| --- | --- | --- |
| dtype | Same as the source | `float32` |
| nodata | Source nodata; else `dst_nodata`; else NaN for float sources | NaN |
| Bands | Same count, order and descriptions as the source | Same |
| CRS, transform, width, height | From `target` or the computed grid | Same |
| Bounds, resolution | Derived from the grid by `RasterMetadata` | Same |

Interpolated values are written as float32 so that bilinear or cubic results
are not rounded back to integers and cannot collide with an integer nodata
value. Nearest output keeps the source dtype, so classes and counts stay exact.

## Validity and nodata

A destination pixel is **invalid** when no valid source pixel contributes to
it. That covers source nodata, an internal GeoTIFF mask, and areas outside the
source footprint. Validity comes from GDAL's warped alpha band, so internal
masks are honoured without reading them into memory. Invalid pixels are set to
the destination nodata value. Zero is never treated as missing data.

| Source | Nearest output nodata |
| --- | --- |
| Has numeric nodata | That value (or `dst_nodata` if given and unused by valid pixels) |
| Integer, no nodata | `dst_nodata` is required |
| Internal mask, no nodata | `dst_nodata` is required |
| Float, no nodata | NaN |

When `dst_nodata` differs from the source nodata, the source is scanned in
bounded strips and the request fails if any *valid* source pixel already has
that value (masked or nodata pixels do not count). `dst_nodata` must fit the
output dtype. Continuous output always uses NaN; a numeric `dst_nodata` is
rejected there.

For bilinear, cubic and average, GDAL excludes invalid source pixels from each
kernel and re-weights the valid ones. A destination pixel stays valid if at
least one valid source pixel contributes.

## Memory and disk

- The destination is written in full-width horizontal strips. Each strip holds
  the bands plus one alpha band, sized to use at most half of
  `warp_mem_limit_mb`; the same limit is passed to GDAL as `warp_mem_limit`.
  Peak array memory is therefore about `warp_mem_limit_mb / 2` plus GDAL's warp
  buffers (at most `warp_mem_limit_mb`) and its block cache (`GDAL_CACHEMAX`).
- The source is never read into a NumPy array. GDAL reads only the source
  blocks each strip needs. The optional `dst_nodata` collision check reads the
  source in strips of the same size.
- Disk: one uncompressed GeoTIFF of `width x height x bands x itemsize` bytes.
  No temporary files are created.

## Failure policy

| Problem | Exception |
| --- | --- |
| Source missing, unreadable, or not a GeoTIFF | `InvalidEOInputError` / `UnsupportedDataFormatError` |
| Source has no CRS (never guessed) | `InvalidRasterMetadataError` |
| Rotated or sheared source or target grid | `InvalidRasterMetadataError` |
| Target grid without CRS | `InvalidRasterMetadataError` |
| Conflicting or missing grid definition, `dst_crs` not matching `target` | `InvalidEOInputError` |
| Invalid CRS, resolution, memory limit or resampling method | `InvalidEOInputError` |
| Bilinear/cubic/average with `categorical=True`, or categorical float data | `InvalidEOInputError` |
| Missing `dst_nodata`, or `dst_nodata` used by valid pixels | `InvalidEOInputError` |
| `dst_nodata` outside the output dtype's range | `InvalidRasterMetadataError` |
| Destination grid does not overlap the source | `InvalidEOInputError` |
| Destination exists or its folder is missing | `InvalidEOInputError` |
| GDAL fails while computing the grid or warping | `GeospatialProcessingError` |

All validation happens before anything is written. Existing files are never
overwritten. If warping fails after the destination was created, the partial
file is deleted. The source is never modified. An all-invalid source (every
pixel nodata) produces an all-nodata output rather than an error.

## Example

```python
from rasterio.enums import Resampling

from eo_toolkit.io import read_metadata
from eo_toolkit.preprocessing.transformations import transform_raster

# 10 m band averaged to 20 m (float32, NaN nodata)
transform_raster("b04_10m.tif", "b04_20m.tif", resolution=20, resampling=Resampling.average)

# reproject to WGS84 with bilinear interpolation
transform_raster(
    "b04_10m.tif", "b04_wgs84.tif", dst_crs="EPSG:4326", resampling=Resampling.bilinear
)

# align a land-cover map to the 20 m grid; categorical keeps classes intact
transform_raster(
    "landcover.tif",
    "landcover_20m.tif",
    target=read_metadata("b04_20m.tif"),
    resampling=Resampling.nearest,
    categorical=True,
)
```

The offline example writes synthetic inputs and runs all three:

```bash
python examples/preprocessing/transformations/transform_synthetic.py --output-dir out
```

## Tests

```bash
python -m pytest -o addopts= tests/unit/preprocessing/transformations
```

The tests use deterministic synthetic GeoTIFFs only (no network or real
imagery). They check hand-computed nearest and average results, constant and
gradient rasters against direct `rasterio.warp.reproject`, reprojection grids
against `calculate_default_transform`, categorical integrity, nodata islands,
uncovered areas, internal masks, multiple bands, every error above, that the
memory limit reaches GDAL, and that reads happen in bounded strips without a
full source read.

## Limitations

- **Interpolation adds no information.** Upsampling makes smaller pixels, not
  more detail; averaging and bilinear smooth extremes.
- **Rotated or sheared grids are rejected** on both source and target,
  including GeoTIFFs with rotation terms in their geotransform.
- **Poles and the antimeridian.** Computed grids come from GDAL's suggested
  output bounds. Rasters that cross the antimeridian or reach the poles can
  produce very wide or distorted grids. Supply an explicit `target` grid there
  and inspect the result.
- **Axis order.** Coordinates follow Rasterio's traditional GIS order
  (x/easting/longitude first), including for EPSG:4326.
- **Datum shifts** depend on the PROJ transformation grids installed. Without
  them, PROJ may fall back to a less accurate transformation without warning.
- **Validity is binary.** A partially covered edge pixel is valid if any valid
  source pixel contributes; no coverage fraction is written.
- Only the modelled metadata (CRS, grid, nodata, band descriptions) is written;
  other GDAL tags, color tables and overviews are not copied.
- Local GeoTIFF input and output only; use Rasterio directly for remote COGs.

## References

- [Rasterio: resampling](https://rasterio.readthedocs.io/en/stable/topics/resampling.html)
- [Rasterio: reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html)
- [Rasterio: virtual warping (WarpedVRT)](https://rasterio.readthedocs.io/en/stable/topics/virtual-warping.html)
