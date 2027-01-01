"""Private bounded GDAL warp helper for the raster transformations (#9).

The destination grid is filled in horizontal strips. Each strip is warped by a
GDAL warped VRT (``rasterio.vrt.WarpedVRT``) with an alpha band, so GDAL reads
only the source blocks it needs and reports which destination pixels are
covered by valid source pixels. The source raster is never read into a NumPy
array; the largest arrays held are one strip of the destination.
"""

import math
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from affine import Affine
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.errors import RasterioError
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window

from eo_toolkit.exceptions import GeospatialProcessingError

MIB = 1024 * 1024


def strip_rows(width: int, count: int, dtype: str, warp_mem_limit_mb: int, height: int) -> int:
    """Rows per destination strip so one strip (bands + alpha) stays within the limit.

    Half of the limit is reserved for GDAL's own warp buffers.
    """
    bytes_per_row = width * (count + 1) * np.dtype(dtype).itemsize
    rows = (warp_mem_limit_mb * MIB // 2) // max(bytes_per_row, 1)
    return int(max(1, min(height, rows)))


def warp_to_file(
    source: rasterio.io.DatasetReader,
    destination: str | PathLike[str],
    *,
    dst_crs: CRS,
    dst_transform: Affine,
    width: int,
    height: int,
    resampling: Resampling,
    work_dtype: str,
    dst_nodata: float | int,
    warp_mem_limit_mb: int,
) -> None:
    """Warp every band of ``source`` onto the destination grid, strip by strip.

    Destination pixels whose GDAL alpha is 0 (no valid source pixel contributes,
    including pixels outside the source footprint) are set to ``dst_nodata``.
    The caller is responsible for refusing existing outputs and for cleanup.
    """
    count = source.count
    profile: dict[str, Any] = {
        "driver": "GTiff",
        "width": width,
        "height": height,
        "count": count,
        "dtype": work_dtype,
        "crs": dst_crs,
        "transform": dst_transform,
        "nodata": dst_nodata,
    }
    rows = strip_rows(width, count, work_dtype, warp_mem_limit_mb, height)
    indexes = list(range(1, count + 1))
    try:
        with (
            WarpedVRT(
                source,
                crs=dst_crs,
                transform=dst_transform,
                width=width,
                height=height,
                resampling=resampling,
                dtype=work_dtype,
                add_alpha=True,
                warp_mem_limit=warp_mem_limit_mb,
            ) as vrt,
            rasterio.open(Path(destination), "w", **profile) as out,
        ):
            for row_off in range(0, height, rows):
                window = Window(0, row_off, width, min(rows, height - row_off))
                values = vrt.read(indexes=indexes, window=window)
                alpha = vrt.read(count + 1, window=window)
                invalid = alpha == 0
                if invalid.any():
                    values[:, invalid] = dst_nodata
                out.write(values, window=window)
            if any(source.descriptions):
                out.descriptions = source.descriptions
    except (RasterioError, OSError, ValueError, MemoryError) as exc:
        raise GeospatialProcessingError(f"Warping to {destination} failed: {exc}") from exc


def nodata_collides(source: rasterio.io.DatasetReader, value: float | int, rows: int) -> bool:
    """True if any *valid* source pixel equals ``value``; reads in bounded row strips."""
    if isinstance(value, float) and math.isnan(value):
        return False
    for row_off in range(0, source.height, rows):
        window = Window(0, row_off, source.width, min(rows, source.height - row_off))
        data = source.read(window=window)
        valid = source.read_masks(window=window) > 0
        if np.any(valid & (data == value)):
            return True
    return False
