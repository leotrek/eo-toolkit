"""Private constants for the raster transformation tests (#9)."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_origin

UTM33 = CRS.from_epsg(32633)
WGS84 = CRS.from_epsg(4326)
# 10 m pixels, upper-left corner at (500000, 4000040) in UTM zone 33N
GRID = from_origin(500_000, 4_000_040, 10, 10)


def read_all(path: Path) -> np.ndarray:
    """Read a small test output (fixtures are tiny, so a full read is fine here)."""
    with rasterio.open(path) as dataset:
        return dataset.read()
