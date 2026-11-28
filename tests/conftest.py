from pathlib import Path

import numpy as np
import pytest
from rasterio.crs import CRS
from rasterio.transform import from_origin

from eo_toolkit.io import RasterMetadata, write_geotiff


@pytest.fixture
def raster(tmp_path: Path) -> tuple[Path, np.ndarray, RasterMetadata]:
    data = np.arange(60, dtype="int16").reshape(3, 4, 5)
    data[0, 0, 0] = -999
    metadata = RasterMetadata(
        CRS.from_epsg(32633),
        from_origin(100, 200, 10, 10),
        5,
        4,
        3,
        "int16",
        -999,
        ("red", "green", "blue"),
    )
    path = tmp_path / "source.tif"
    write_geotiff(path, data, metadata)
    return path, data, metadata
