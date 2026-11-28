"""Array-free, immutable raster metadata."""

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from affine import Affine
from rasterio.coords import BoundingBox
from rasterio.crs import CRS
from rasterio.transform import array_bounds

from eo_toolkit.exceptions import InvalidRasterMetadataError


@dataclass(frozen=True)
class RasterMetadata:
    """A homogeneous raster grid; transform maps pixel corners to CRS coordinates.

    CRS may be absent in source data. Writing requires an explicit CRS.
    JSON encodes non-finite nodata as strings ("NaN", "Infinity", "-Infinity").
    """

    crs: CRS | None
    transform: Affine
    width: int
    height: int
    count: int
    dtype: str
    nodata: float | int | None = None
    band_descriptions: tuple[str | None, ...] = ()

    def __post_init__(self) -> None:
        if any(type(v) is not int or v <= 0 for v in (self.width, self.height, self.count)):
            raise InvalidRasterMetadataError(
                "Width, height and band count must be positive integers"
            )
        if (
            not isinstance(self.transform, Affine)
            or not all(math.isfinite(v) for v in self.transform[:6])
            or self.transform.determinant == 0
        ):
            raise InvalidRasterMetadataError("Transform must be finite and invertible")
        if self.crs is not None and not isinstance(self.crs, CRS):
            raise InvalidRasterMetadataError("CRS must be a Rasterio CRS or None")
        try:
            dtype = np.dtype(self.dtype)
        except TypeError as exc:
            raise InvalidRasterMetadataError(f"Invalid dtype: {self.dtype}") from exc
        if dtype.kind not in "uifc":
            raise InvalidRasterMetadataError(f"Unsupported raster dtype: {self.dtype}")
        if self.band_descriptions and len(self.band_descriptions) != self.count:
            raise InvalidRasterMetadataError("Band descriptions must match band count")
        if self.nodata is not None:
            if dtype.kind in "ui" and (
                not math.isfinite(self.nodata)
                or not np.iinfo(dtype).min <= self.nodata <= np.iinfo(dtype).max
                or int(self.nodata) != self.nodata
            ):
                raise InvalidRasterMetadataError("Nodata is outside the integer dtype range")
            if (
                dtype.kind == "f"
                and math.isfinite(self.nodata)
                and (abs(self.nodata) > np.finfo(dtype).max)
            ):
                raise InvalidRasterMetadataError("Nodata is outside the floating dtype range")

    @property
    def bounds(self) -> BoundingBox:
        """Axis-aligned bounds, including rotated grids."""
        return BoundingBox(*array_bounds(self.height, self.width, self.transform))

    @property
    def resolution(self) -> tuple[float, float]:
        """Pixel size along each grid axis, in CRS units."""
        return (
            math.hypot(self.transform.a, self.transform.d),
            math.hypot(self.transform.b, self.transform.e),
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a strict JSON-compatible mapping without raster pixels."""
        nodata: float | int | str | None = self.nodata
        if isinstance(nodata, (int, float)) and not math.isfinite(nodata):
            nodata = "NaN" if math.isnan(nodata) else ("Infinity" if nodata > 0 else "-Infinity")
        return {
            "crs": self.crs.to_string() if self.crs else None,
            "transform": list(self.transform[:6]),
            "bounds": list(self.bounds),
            "width": self.width,
            "height": self.height,
            "count": self.count,
            "dtype": self.dtype,
            "nodata": nodata,
            "resolution": list(self.resolution),
            "band_descriptions": list(self.band_descriptions),
        }
