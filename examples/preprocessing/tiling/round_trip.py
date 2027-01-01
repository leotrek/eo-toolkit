"""Reorder two bands and rebuild a small, rotated GeoTIFF from overlapping windows."""

import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from affine import Affine
from rasterio.crs import CRS

from eo_toolkit.io import RasterMetadata, read_geotiff, write_geotiff
from eo_toolkit.preprocessing.tiling import RasterTile, iter_tiles, reconstruct_tiles


def main() -> None:
    """Check exact values and metadata using only temporary, synthetic files."""
    source = RasterMetadata(
        crs=CRS.from_epsg(32631),
        transform=Affine(10, 2, 400000, 1, -8, 4600000),
        width=7,
        height=5,
        count=2,
        dtype="float32",
        nodata=-9999,
        band_descriptions=("red", "near infrared"),
    )
    values = np.arange(70, dtype=source.dtype).reshape(2, 5, 7)
    values[1, 2, 3] = -9999

    with TemporaryDirectory() as directory:
        path = Path(directory) / "scene.tif"
        output = Path(directory) / "result.tif"
        write_geotiff(path, values, source)
        target = replace(source, band_descriptions=("near infrared", "red"))
        tiles = iter_tiles(path, tile_size=(3, 4), overlap=(1, 1), bands=(2, 1))
        # Optional transport step. Only one tile is serialized at a time.
        restored = (
            RasterTile.from_dict(json.loads(json.dumps(tile.to_dict(), allow_nan=False)))
            for tile in tiles
        )
        result = reconstruct_tiles(restored, output, target=target, aggregation="mean")

        # A complete read is practical here only because the example is tiny.
        actual, metadata = read_geotiff(output)
        np.testing.assert_array_equal(actual, values[[1, 0]])
        assert metadata == target
        print("Uncovered", result.uncovered)
        print("Covered but invalid", result.covered_invalid)


if __name__ == "__main__":
    main()
