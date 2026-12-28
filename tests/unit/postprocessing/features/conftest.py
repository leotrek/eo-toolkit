"""Private fixtures for the feature-extraction tests (#19)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import rasterio
from _feature_fixtures import GRID, UTM33
from affine import Affine
from rasterio.crs import CRS


@pytest.fixture
def write_tif(tmp_path: Path) -> Callable[..., Path]:
    """Write a single-band GeoTIFF directly with Rasterio and return its path."""

    def _write(
        array: np.ndarray,
        *,
        name: str = "mask.tif",
        crs: CRS | None = UTM33,
        transform: Affine = GRID,
        nodata: float | None = 255,
        internal_mask: np.ndarray | None = None,
        **extra: Any,
    ) -> Path:
        path = tmp_path / name
        profile: dict[str, Any] = {
            "driver": "GTiff",
            "width": array.shape[1],
            "height": array.shape[0],
            "count": 1,
            "dtype": str(array.dtype),
            "transform": transform,
            "nodata": nodata,
            **extra,
        }
        if crs is not None:
            profile["crs"] = crs
        with rasterio.open(path, "w", **profile) as dataset:
            dataset.write(array, 1)
            if internal_mask is not None:
                dataset.write_mask(internal_mask.astype("uint8") * 255)
        return path

    return _write
