"""Polygonize categorical rasters into GeoJSON-like features in the source CRS.

Both entry points wrap :func:`rasterio.features.shapes` (GDAL ``GDALPolygonize``)
with the raster's true affine transform, so rotated and sheared grids are
handled by GDAL rather than by a custom contour algorithm.

Output coordinates stay in the **source CRS**; they are *not* RFC 7946 GeoJSON.
The CRS is exposed as :attr:`FeatureStream.crs`. Use
:func:`eo_toolkit.postprocessing.features.write_feature_collection` to publish
WGS84 GeoJSON.

Memory: GDAL polygonization processes the band row by row, but it keeps every
open polygon in memory until it closes, so memory depends on the complexity of
connected regions (number and length of region boundaries), not only on raster
size. It is not strictly bounded by any raster window size, and the raster is
not split into tiles, so no seam artifacts are introduced.
"""

from collections.abc import Callable, Collection, Iterator
from contextlib import ExitStack
from os import PathLike
from types import TracebackType
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
import rasterio
from affine import Affine
from rasterio.crs import CRS
from rasterio.enums import MaskFlags
from rasterio.errors import RasterioError
from rasterio.features import shapes

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.io import RasterMetadata, open_geotiff

PathInput = str | PathLike[str]
Connectivity = Literal[4, 8]
Feature = dict[str, Any]

# Integer dtypes GDAL can polygonize without loss; uint64 can exceed GDAL's int64
# buffer and floating point rasters are continuous, so both are rejected.
SUPPORTED_DTYPES = frozenset(
    {"bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32"}
)


class FeatureStream(Iterator[Feature]):
    """Lazy iterator of polygon features plus the grid they were extracted from.

    Each item is a GeoJSON-like Feature mapping::

        {"type": "Feature", "id": 1,
         "geometry": {"type": "Polygon", "coordinates": [...]},  # source CRS
         "properties": {"class_value": 3}}

    ``id`` is a 1-based integer assigned in GDAL output order, which is
    deterministic for a given raster, class selection and connectivity.
    File-backed streams hold the dataset open until exhausted or closed; use the
    stream as a context manager (or call :meth:`close`) when stopping early.
    """

    def __init__(
        self,
        features: Iterator[Feature],
        *,
        crs: CRS | None,
        transform: Affine,
        connectivity: Connectivity,
        foreground_classes: tuple[int, ...],
        closer: Callable[[], None] | None = None,
    ) -> None:
        self._features = features
        self._closer = closer
        self._closed = False
        #: Source CRS of every coordinate (``None`` if the raster has no CRS).
        self.crs = crs
        #: Affine transform mapping pixel corners to source CRS coordinates.
        self.transform = transform
        #: Pixel connectivity used to group regions (4 or 8).
        self.connectivity = connectivity
        #: Class values included in the output, sorted.
        self.foreground_classes = foreground_classes

    def __iter__(self) -> "FeatureStream":
        return self

    def __next__(self) -> Feature:
        if self._closed:
            raise StopIteration
        try:
            return next(self._features)
        except StopIteration:
            self.close()
            raise
        except BaseException:
            self.close()
            raise

    @property
    def closed(self) -> bool:
        """True once the stream is exhausted, failed or closed."""
        return self._closed

    def close(self) -> None:
        """Release the underlying dataset; safe to call more than once."""
        if self._closed:
            return
        self._closed = True
        close_features = getattr(self._features, "close", None)
        try:
            if callable(close_features):
                close_features()
        finally:
            if self._closer is not None:
                self._closer()

    def __enter__(self) -> "FeatureStream":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def _normalize_connectivity(connectivity: Any) -> Connectivity:
    if isinstance(connectivity, bool) or connectivity not in (4, 8):
        raise InvalidEOInputError("Connectivity must be 4 or 8")
    return 4 if connectivity == 4 else 8


def _normalize_classes(classes: Collection[Any], dtype: np.dtype[Any]) -> tuple[int, ...]:
    """Validate explicit foreground classes against the raster dtype."""
    if isinstance(classes, str | bytes) or not isinstance(classes, Collection):
        raise InvalidEOInputError("foreground_classes must be a collection of integers")
    values: set[int] = set()
    for value in classes:
        if isinstance(value, bool) and dtype.kind == "b":
            values.add(int(value))
            continue
        if isinstance(value, bool) or not isinstance(value, int | np.integer):
            raise InvalidEOInputError(f"Class values must be integers, got {value!r}")
        values.add(int(value))
    if not values:
        raise InvalidEOInputError("foreground_classes must name at least one class")
    low, high = (0, 1) if dtype.kind == "b" else (np.iinfo(dtype).min, np.iinfo(dtype).max)
    outside = sorted(v for v in values if not low <= v <= high)
    if outside:
        raise InvalidEOInputError(f"Class values {outside} are outside the {dtype} range")
    return tuple(sorted(values))


def _check_dtype(dtype: np.dtype[Any]) -> None:
    if dtype.name not in SUPPORTED_DTYPES:
        if dtype.kind in "fc":
            raise InvalidEOInputError(
                f"Polygonization needs a categorical raster; {dtype} values are "
                "continuous. Classify the data into integer classes first."
            )
        raise InvalidEOInputError(
            f"Unsupported raster dtype {dtype}; use bool or an integer type "
            f"({', '.join(sorted(SUPPORTED_DTYPES))})"
        )


def _feature_iterator(
    source: Any,
    *,
    mask: npt.NDArray[np.bool_] | None,
    transform: Affine,
    connectivity: Connectivity,
    classes: frozenset[int],
    closer: Callable[[], None] | None,
) -> Iterator[Feature]:
    """Yield class-filtered features with sequential ids, closing resources at the end."""
    feature_id = 0
    try:
        for geometry, value in shapes(
            source, mask=mask, connectivity=connectivity, transform=transform
        ):
            class_value = int(value)
            if class_value not in classes:
                continue
            feature_id += 1
            yield {
                "type": "Feature",
                "id": feature_id,
                "geometry": geometry,
                "properties": {"class_value": class_value},
            }
    except (RasterioError, ValueError) as exc:
        raise GeospatialProcessingError(f"Polygonization failed: {exc}") from exc
    finally:
        if closer is not None:
            closer()


def polygonize_raster(
    path: PathInput,
    *,
    foreground_classes: Collection[int],
    connectivity: Connectivity = 4,
    band: int = 1,
) -> FeatureStream:
    """Lazily polygonize one band of a local categorical GeoTIFF.

    The band is passed to GDAL as a Rasterio band source, so no full NumPy array
    of the raster is allocated. Pixels equal to the band's nodata value are never
    part of the output. Only ``foreground_classes`` are yielded.

    Parameters
    ----------
    path:
        Local GeoTIFF with an integer band.
    foreground_classes:
        Explicit class values to include. Must not contain the nodata value.
    connectivity:
        4 (edge neighbours) or 8 (edge and diagonal neighbours).
    band:
        1-based band index (default 1).

    Raises
    ------
    InvalidEOInputError
        Missing file, bad band, float/unsupported dtype, invalid classes or
        connectivity, nodata listed as a class, or an internal mask band (use
        :func:`polygonize_array` with an explicit ``valid_mask`` instead).
    UnsupportedDataFormatError
        The file is not a GeoTIFF.
    """
    connectivity = _normalize_connectivity(connectivity)
    stack = ExitStack()
    dataset = stack.enter_context(open_geotiff(path))
    try:
        if type(band) is not int or band not in dataset.indexes:
            raise InvalidEOInputError(f"Band must be a 1-based index in 1..{dataset.count}")
        dtype = np.dtype(dataset.dtypes[band - 1])
        _check_dtype(dtype)
        classes = _normalize_classes(foreground_classes, dtype)
        flags = dataset.mask_flag_enums[band - 1]
        if MaskFlags.per_dataset in flags or MaskFlags.alpha in flags:
            raise InvalidEOInputError(
                "This GeoTIFF uses an internal mask or alpha band. The path API only "
                "honours a nodata value; read the band and use polygonize_array with "
                "an explicit valid_mask."
            )
        nodata = dataset.nodatavals[band - 1]
        if nodata is not None and int(nodata) in classes:
            raise InvalidEOInputError(
                f"Nodata value {int(nodata)} cannot also be a foreground class"
            )
        crs, transform = dataset.crs, dataset.transform
        source = rasterio.band(dataset, band)
    except BaseException:
        stack.close()
        raise
    features = _feature_iterator(
        source,
        mask=None,
        transform=transform,
        connectivity=connectivity,
        classes=frozenset(classes),
        closer=stack.close,
    )
    return FeatureStream(
        features,
        crs=crs,
        transform=transform,
        connectivity=connectivity,
        foreground_classes=classes,
        closer=stack.close,
    )


def polygonize_array(
    array: npt.NDArray[Any],
    metadata: RasterMetadata,
    *,
    foreground_classes: Collection[int],
    connectivity: Connectivity = 4,
    valid_mask: npt.NDArray[np.bool_] | None = None,
) -> FeatureStream:
    """Polygonize an in-memory single-band categorical array.

    ``array`` may be ``(rows, columns)`` or ``(1, rows, columns)`` and must match
    ``metadata`` (one band, same width/height). Pixels are excluded when they
    equal ``metadata.nodata``, are masked in a NumPy masked array (``True`` =
    invalid), or are ``False`` in ``valid_mask`` (``True`` = usable). Boolean
    arrays are converted to ``uint8`` (``True`` = class 1) and need
    ``metadata.dtype == "uint8"``; other arrays must match ``metadata.dtype``.

    The array is already in memory, so this path allocates one boolean mask of
    the same shape plus, for boolean input, one ``uint8`` copy.
    """
    connectivity = _normalize_connectivity(connectivity)
    if not isinstance(array, np.ndarray):
        raise InvalidEOInputError("array must be a NumPy array")
    if not isinstance(metadata, RasterMetadata):
        raise InvalidRasterMetadataError("metadata must be a RasterMetadata instance")
    data = array[0] if array.ndim == 3 and array.shape[0] == 1 else array
    if data.ndim != 2:
        raise InvalidEOInputError("Expected a single-band (rows, columns) array")
    if metadata.count != 1 or data.shape != (metadata.height, metadata.width):
        raise InvalidRasterMetadataError(
            f"Array shape {array.shape} does not match single-band metadata "
            f"({metadata.count}, {metadata.height}, {metadata.width})"
        )
    _check_dtype(data.dtype)
    is_bool = data.dtype.kind == "b"
    if is_bool and np.dtype(metadata.dtype) != np.dtype("uint8"):
        raise InvalidRasterMetadataError('Boolean arrays need metadata.dtype == "uint8"')
    if not is_bool and data.dtype != np.dtype(metadata.dtype):
        raise InvalidRasterMetadataError(
            f"Array dtype {data.dtype} does not match metadata dtype {metadata.dtype}"
        )
    classes = _normalize_classes(foreground_classes, data.dtype)

    values = np.ma.getdata(data)
    if is_bool:
        values = values.astype(np.uint8)
    valid = ~np.ma.getmaskarray(data)
    if metadata.nodata is not None:
        if int(metadata.nodata) in classes:
            raise InvalidEOInputError(
                f"Nodata value {int(metadata.nodata)} cannot also be a foreground class"
            )
        valid &= values != metadata.nodata
    if valid_mask is not None:
        mask_array = np.asarray(valid_mask)
        if mask_array.dtype != np.bool_ or mask_array.shape != values.shape:
            raise InvalidEOInputError("valid_mask must be a boolean array shaped like the band")
        valid &= mask_array
    valid &= np.isin(values, classes)

    features = _feature_iterator(
        values,
        mask=valid,
        transform=metadata.transform,
        connectivity=connectivity,
        classes=frozenset(classes),
        closer=None,
    )
    return FeatureStream(
        features,
        crs=metadata.crs,
        transform=metadata.transform,
        connectivity=connectivity,
        foreground_classes=classes,
    )
