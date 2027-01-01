"""Small, deterministic fixtures local to the tiling contribution."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.crs import CRS

from eo_toolkit.io import RasterMetadata


@pytest.fixture
def grid() -> RasterMetadata:
    return RasterMetadata(
        CRS.from_epsg(32631),
        Affine(10, 2, 400000, 1, -8, 4600000),
        7,
        5,
        3,
        "int16",
        -9999,
        ("red", "green", "infrared"),
    )


@pytest.fixture
def cube() -> np.ndarray:
    values = np.arange(105, dtype="int16").reshape(3, 5, 7)
    values[2, 3, 5] = -9999
    return values


@pytest.fixture
def scene(tmp_path: Path, grid: RasterMetadata, cube: np.ndarray) -> Path:
    path = tmp_path / "synthetic.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=grid.width,
        height=grid.height,
        count=grid.count,
        crs=grid.crs,
        transform=grid.transform,
        dtype=grid.dtype,
        nodata=grid.nodata,
        compress="deflate",
    ) as ds:
        ds.write(cube)
        ds.descriptions = grid.band_descriptions
        ds.update_tags(SENSOR_ID="demo", ACQUISITION_TIME="2026-03-12T10:00:00Z", COMMENT="private")
        ds.scales = (0.25, 0.5, 1.0)
        ds.offsets = (1, 2, 3)
        ds.units = ("m", "K", "m")
    return path
