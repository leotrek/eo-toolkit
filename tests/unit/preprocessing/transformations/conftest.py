"""Private fixtures for the raster transformation tests (#9)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import rasterio
from _transform_fixtures import GRID, UTM33
from affine import Affine
from rasterio.crs import CRS


@pytest.fixture
def write_tif(tmp_path: Path) -> Callable[..., Path]:
    """Write a 2D (one band) or 3D band-first GeoTIFF directly with Rasterio."""

    def _write(
        array: np.ndarray,
        *,
        name: str = "source.tif",
        crs: CRS | None = UTM33,
        transform: Affine = GRID,
        nodata: float | None = None,
        internal_mask: np.ndarray | None = None,
        descriptions: tuple[str, ...] | None = None,
    ) -> Path:
        data = array[np.newaxis] if array.ndim == 2 else array
        path = tmp_path / name
        profile: dict[str, Any] = {
            "driver": "GTiff",
            "width": data.shape[2],
            "height": data.shape[1],
            "count": data.shape[0],
            "dtype": str(data.dtype),
            "transform": transform,
            "nodata": nodata,
        }
        if crs is not None:
            profile["crs"] = crs
        with rasterio.open(path, "w", **profile) as dataset:
            dataset.write(data)
            if internal_mask is not None:
                dataset.write_mask(internal_mask.astype("uint8") * 255)
            if descriptions:
                dataset.descriptions = descriptions
        return path

    return _write
