"""Private synthetic rasters for the feature-extraction tests (#19)."""

import numpy as np
from affine import Affine
from rasterio.crs import CRS
from rasterio.transform import from_origin

from eo_toolkit.io import RasterMetadata

UTM33 = CRS.from_epsg(32633)
GRID = from_origin(500_000, 5_000_000, 30, 30)


def categorical() -> np.ndarray:
    """6x6 uint8 mask: class 1 ring with a hole, class 2 pixel, nodata 255, class 3 pixel."""
    a = np.zeros((6, 6), dtype="uint8")
    a[1:5, 1:5] = 1
    a[2:4, 2:4] = 0  # hole
    a[0, 5] = 2
    a[5, 0] = 255  # nodata
    a[5, 5] = 3  # excluded class in most tests
    return a


def metadata_for(
    array: np.ndarray,
    *,
    crs: CRS | None = UTM33,
    transform: Affine = GRID,
    nodata: float | None = 255,
    dtype: str | None = None,
) -> RasterMetadata:
    return RasterMetadata(
        crs,
        transform,
        array.shape[-1],
        array.shape[-2],
        1,
        dtype or str(array.dtype),
        nodata,
    )
