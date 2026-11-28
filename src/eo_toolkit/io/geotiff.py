"""Local GeoTIFF access backed by Rasterio; windows keep reads bounded."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import rasterio
from rasterio.errors import RasterioError
from rasterio.windows import Window

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
    UnsupportedDataFormatError,
)
from eo_toolkit.io.metadata import RasterMetadata

PathInput = str | PathLike[str]


@contextmanager
def open_geotiff(path: PathInput) -> Iterator[rasterio.io.DatasetReader]:
    """Open a local GTiff dataset, closing it when the context exits."""
    if not Path(path).is_file():
        raise InvalidEOInputError(f"Raster file does not exist: {path}")
    try:
        dataset = rasterio.open(path)
    except (RasterioError, OSError) as exc:
        raise InvalidEOInputError(f"Cannot open raster {path}: {exc}") from exc
    try:
        if dataset.driver != "GTiff":
            raise UnsupportedDataFormatError(f"Expected GeoTIFF, got {dataset.driver}: {path}")
        yield dataset
    finally:
        dataset.close()


def metadata_from_dataset(dataset: rasterio.io.DatasetReader) -> RasterMetadata:
    """Inspect dataset headers only; pixels are never read."""
    if len(set(dataset.dtypes)) != 1 or len(set(dataset.nodatavals)) > 1:
        # NaN nodata compares unequal; Rasterio normally shares one nodata across GTiff bands.
        if len(set(dataset.dtypes)) != 1 or not all(
            np.array_equal(v, dataset.nodatavals[0], equal_nan=True) for v in dataset.nodatavals
        ):
            raise InvalidRasterMetadataError("Bands must share dtype and nodata")
    return RasterMetadata(
        crs=dataset.crs,
        transform=dataset.transform,
        width=dataset.width,
        height=dataset.height,
        count=dataset.count,
        dtype=dataset.dtypes[0],
        nodata=dataset.nodata,
        band_descriptions=dataset.descriptions,
    )


def read_metadata(path: PathInput) -> RasterMetadata:
    """Read GeoTIFF metadata without allocating pixel arrays."""
    with open_geotiff(path) as dataset:
        return metadata_from_dataset(dataset)


def read_geotiff(
    path: PathInput,
    *,
    bands: Sequence[int] | None = None,
    window: Window | None = None,
    masked: bool = False,
) -> tuple[npt.NDArray[Any], RasterMetadata]:
    """Read bands (1-based) into (bands, rows, columns), with matching grid metadata.

    Windows must have positive integer dimensions and lie entirely inside the raster.
    masked=True returns a NumPy masked array using Rasterio's validity mask.
    """
    with open_geotiff(path) as dataset:
        indexes = list(bands) if bands is not None else list(dataset.indexes)
        if not indexes or any(type(i) is not int or i not in dataset.indexes for i in indexes):
            raise InvalidEOInputError(f"Bands must be 1-based indexes in 1..{dataset.count}")
        if window is not None:
            values = (window.col_off, window.row_off, window.width, window.height)
            if any(not np.isfinite(v) or int(v) != v for v in values) or (
                window.col_off < 0
                or window.row_off < 0
                or window.width <= 0
                or window.height <= 0
                or window.col_off + window.width > dataset.width
                or window.row_off + window.height > dataset.height
            ):
                raise InvalidEOInputError("Window must be an integer region inside the raster")
        source = metadata_from_dataset(dataset)
        try:
            data = dataset.read(indexes=indexes, window=window, masked=masked)
        except (RasterioError, ValueError) as exc:
            raise GeospatialProcessingError(f"Cannot read raster {path}: {exc}") from exc
        metadata = RasterMetadata(
            crs=source.crs,
            transform=dataset.window_transform(window) if window else source.transform,
            width=data.shape[2],
            height=data.shape[1],
            count=len(indexes),
            dtype=source.dtype,
            nodata=source.nodata,
            band_descriptions=tuple(dataset.descriptions[i - 1] for i in indexes),
        )
        return data, metadata


def write_geotiff(path: PathInput, data: npt.NDArray[Any], metadata: RasterMetadata) -> None:
    """Write a 2D single-band or 3D band-first array without dtype conversion.

    Existing outputs are refused. Masked arrays must first be explicitly filled.
    Preserves the modeled grid, nodata and descriptions, not arbitrary source tags.
    """
    if np.ma.isMaskedArray(data):
        raise InvalidEOInputError(
            "Fill masked arrays explicitly with a nodata value before writing"
        )
    array = data[np.newaxis, ...] if data.ndim == 2 else data
    if array.shape != (metadata.count, metadata.height, metadata.width):
        raise InvalidRasterMetadataError("Array shape does not match metadata")
    if array.dtype != np.dtype(metadata.dtype):
        raise InvalidRasterMetadataError("Array dtype does not match metadata")
    if metadata.crs is None:
        raise InvalidRasterMetadataError("Writing georeferenced output requires a CRS")
    if Path(path).exists():
        raise InvalidEOInputError(f"Output already exists: {path}")
    try:
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=metadata.width,
            height=metadata.height,
            count=metadata.count,
            dtype=metadata.dtype,
            crs=metadata.crs,
            transform=metadata.transform,
            nodata=metadata.nodata,
        ) as dataset:
            dataset.write(array)
            if metadata.band_descriptions:
                dataset.descriptions = metadata.band_descriptions
    except (RasterioError, OSError, ValueError, TypeError) as exc:
        raise GeospatialProcessingError(f"Cannot write raster {path}: {exc}") from exc
