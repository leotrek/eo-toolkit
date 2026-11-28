"""GeoTIFF I/O and raster metadata public API."""

from eo_toolkit.io.geotiff import (
    metadata_from_dataset,
    open_geotiff,
    read_geotiff,
    read_metadata,
    write_geotiff,
)
from eo_toolkit.io.metadata import RasterMetadata

__all__ = [
    "RasterMetadata",
    "metadata_from_dataset",
    "open_geotiff",
    "read_geotiff",
    "read_metadata",
    "write_geotiff",
]
