# Tiling and reconstructing a GeoTIFF

Use `eo_toolkit.preprocessing.tiling` to process a local GeoTIFF one window at a
time and put the results back on the same pixel grid. The output can have a new
band count, dtype and nodata value. No resampling, acquisition or inference runs.

## Try it offline

From a clean checkout, install the foundation and its development tools in a
Python 3.11+ virtual environment. There are no extra requirements for [#5](https://github.com/leotrek/eo-toolkit/issues/5).

```bash
python -m pip install -e ".[dev]"
python examples/preprocessing/tiling/round_trip.py
python -m pytest -o addopts= tests/unit/preprocessing/tiling
```

The example creates a rotated 7 by 5 raster, selects bands 2 and 1, serializes
overlapping tiles and averages the valid samples. It checks every output value
and the grid before deleting its temporary files. It prints `Uncovered (0, 0)`
and `Covered but invalid (1, 0)`. One missing reading in the original second band
is still missing after moving that band to the first position.

## Read and write

```python
from eo_toolkit.io import read_metadata
from eo_toolkit.preprocessing.tiling import iter_tiles, reconstruct_tiles

target = read_metadata("scene.tif")
tiles = iter_tiles("scene.tif", tile_size=(256, 512), overlap=(16, 32))
result = reconstruct_tiles(tiles, "copy.tif", target=target, aggregation="first")
print(result.uncovered, result.covered_invalid)
```

Both paths accept `str` or `os.PathLike[str]`. These are local files only.

- `iter_tiles(path, *, tile_size, overlap=(0, 0), bands=None)` returns a generator
  of `RasterTile`. Sizes and overlaps are integer **(height, width)** pairs in pixels.
  Sizes must be positive. On each axis, overlap must be at least zero and smaller
  than the tile size. The iterator advances by size minus overlap, across each row
  then down. It clips at the right and bottom edges and stops on an axis as soon
  as a window reaches that edge. There is no padding or redundant final strip.
- `bands` is a nonempty sequence of 1-based source band numbers in the desired
  order. The default reads all bands. The generator opens the source once on
  first use. Exhaustion, read errors and explicit `close()` release it. Wrap it in
  `contextlib.closing` if you break out of a loop.
- `reconstruct_tiles(tiles, destination, *, target, aggregation="error", categorical=False)`
  consumes a single iterable in any spatial order. It closes the iterator if it
  has a `close` method. The required `target` is a [RasterMetadata](../architecture.md)
  with a CRS and the full output dimensions and transform. Use a native real
  GeoTIFF dtype supported by your Rasterio installation. Each tile must match
  the target band count, dtype and descriptions. All tiles must agree on band
  order, provenance and their own nodata value.
- The returned `ReconstructionResult` contains `metadata` and two tuples of integer
  pixel counts in output band order. `uncovered` counts locations outside every
  tile. `covered_invalid` counts locations inside at least one tile where no
  sample was usable. Their sum per band is the number of missing pixels.

For a derived product, use `dataclasses.replace` on each tile and its metadata.
Provide the new data, boolean mask, output descriptions, band order and dtype.
Preserve the window and original source grid. Update scales, offsets and units
if the meaning of the bands changes, or set `provenance=None` to omit them.
Set the target metadata accordingly. A grid identifies spatial alignment only.
The caller is responsible for ensuring the tiles belong to the intended scene.

## Tile record

| Field | Meaning |
| --- | --- |
| `data` | Unmasked NumPy array, shape `(bands, height, width)`, in stored units. |
| `valid` | Boolean array of the same shape. True means usable. |
| `metadata` | Subset `RasterMetadata` with the selected bands, window transform, dimensions and derived bounds, including rotation. |
| `window` | Rasterio `Window(col_off, row_off, width, height)` in integer source pixels, wholly inside the grid. |
| `source_grid` | `SourceGrid(crs, transform, width, height)`. `SourceGrid.from_metadata` extracts it from a full header. |
| `bands` | Tuple of 1-based indexes, one per output band. |
| `tile_id` | Nonempty string, unique within a reconstruction. The reader uses `row:column:height:width`. Give independent samples at the same window distinct IDs. |
| `provenance` | Optional `TileProvenance(sensor, acquired_at, scales, offsets, units)`. The first two fields are optional strings, the others are per-band tuples. |

The reader copies `SENSOR_ID` or `SENSOR` and `ACQUISITION_TIME` or `TIFFTAG_DATETIME`
as supplied. The writer uses `SENSOR_ID` and `ACQUISITION_TIME` and sets scales,
offsets and units in band order. Values are never calibrated automatically.
Other source tags, paths and storage settings are omitted. Use plain identifiers
and descriptions without credentials.

`tile.validate()` checks shape, types and spatial consistency. `tile.to_dict()`
and `RasterTile.from_dict(record)` round-trip one tile through strict JSON,
including writable arrays. Version 1 stores the grid and subset headers as fields,
the window in Rasterio order, base64 little-endian data in C order and a base64
mask packed with NumPy's default big bit order. Nonfinite nodata uses the
foundation's string encoding. Treat these as trusted tile records. Validate
storage limits before accepting data from outside your workflow.

## Missing values and overlaps

Usable samples must pass the mask, be finite and differ from tile nodata.
Rasterio masks are inverted into this convention. Valid zeroes participate.
An invalid sample never overwrites a valid one. Duplicate IDs always fail,
even for disjoint masks. Distinct IDs may overlap as follows.

| Aggregation | Rule at a band and pixel |
| --- | --- |
| `error` (default) | Reject a second valid sample. |
| `first` | Keep the first valid sample in iteration order. |
| `last` | Keep the last valid sample in iteration order. |
| `mean` | Sum valid samples in float64, divide by the count and cast once to the target floating dtype. |

Pass `categorical=True` for labels. Averaging categorical or integer products is
rejected. Means are unweighted and can depend on addition order at floating-point
precision. Overflow fails the operation. Counts support up to 4,294,967,294
valid samples per band and pixel.

Both kinds of missing pixel are written as target nodata. A target without
nodata is allowed only if every pixel in every band is valid. Finite nodata
must be representable by the target dtype and the GeoTIFF nodata interface.
A valid output that would collide with this sentinel fails. A nonempty stream
of entirely invalid tiles is allowed with target nodata. An empty stream fails.

## Resource use and failures

Let B be the band count, T the largest input window area and S the sample size
in bytes. Each yielded tile owns B × T × (S + 1) bytes of pixel and validity
payload at most. Keep only the tiles you need. Serializing adds a raw byte copy,
a packed mask and base64 expansion of about one third. The iterator reads only
requested windows, though GDAL can decompress whole underlying source blocks.
Requesting a tile larger than the image intentionally yields one image-sized tile.

Reconstruction holds the input and window-sized value, state and mask buffers,
then scans 128 × 128 blocks to count gaps and write output. Its pixel working
space scales with B × max(T, 16,384). Mean uses 8-byte sums and 4-byte states,
other policies use S-byte values and 1-byte states, plus boolean temporaries.
The GDAL block cache is set to 16 MiB during reconstruction. Codec buffers,
TIFF block directories, SQLite's page cache and caller-held arrays are additional.
Standalone iteration uses GDAL's configured cache.

The instrumented two-band test uses 64 × 80 tiles on 257 × 263 and 1,025 × 1,031
synthetic rasters. It checks 20 and 221 source reads respectively. The largest
source request stays at 5,120 pixels per band and the largest scratch or output
window at 16,384. These are array and I/O bounds, not process memory measurements.

Allow space beside the destination for three tiled files. With P pixels per
band rounded out to full 128 × 128 blocks, budget approximately B × P × (2S + 1)
bytes, or B × P × (S + 12) for mean, plus TIFF headers and the on-disk SQLite
index of tile IDs. The state records coverage even when every input is invalid.

Choose an existing writable directory on a filesystem that supports hard links.
The writer refuses an existing file or mask, overview or auxiliary sidecar.
It links the closed staged GeoTIFF into place without replacing another writer's
file. Normal returns and exceptions clean up temporary files. An interrupted
process can leave a hidden `.tiling-*` directory. Source files are never modified.
Invalid selections, duplicate IDs and conflicts raise `InvalidEOInputError`.
Incompatible grids or product metadata raise `InvalidRasterMetadataError`.
Unsupported formats raise `UnsupportedDataFormatError`. Reading, writing or
arithmetic failures raise `GeospatialProcessingError`.

The implementation uses the existing NumPy, Affine, Rasterio/GDAL and Python
standard library dependencies. It follows Rasterio's [windowed I/O](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)
and [mask conventions](https://rasterio.readthedocs.io/en/stable/topics/masks.html).
No external imagery, network service or accelerator is required.
