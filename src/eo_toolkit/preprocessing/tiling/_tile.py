"""Portable, band-first tiles. No open dataset or source path is part of a tile."""

import base64
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from affine import Affine
from numpy.typing import NDArray
from rasterio.crs import CRS
from rasterio.errors import RasterioError
from rasterio.windows import Window
from rasterio.windows import transform as window_transform

from eo_toolkit.exceptions import InvalidEOInputError, InvalidRasterMetadataError
from eo_toolkit.io import RasterMetadata


@dataclass(frozen=True)
class SourceGrid:
    """The original pixel grid, independent of the product's bands and dtype."""

    crs: CRS | None
    transform: Affine
    width: int
    height: int

    def __post_init__(self) -> None:
        # Apply the foundation's dimension, CRS and affine checks to the grid alone.
        RasterMetadata(self.crs, self.transform, self.width, self.height, 1, "uint8")

    @classmethod
    def from_metadata(cls, metadata: RasterMetadata) -> "SourceGrid":
        """Extract spatial identity only. Two scenes can share a grid."""
        return cls(metadata.crs, metadata.transform, metadata.width, metadata.height)


@dataclass(frozen=True)
class TileProvenance:
    """Optional source tags and radiometric metadata in the tile's band order."""

    sensor: str | None
    acquired_at: str | None
    scales: tuple[float, ...]
    offsets: tuple[float, ...]
    units: tuple[str | None, ...]


def _grid_fields(header: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "crs": None if header["crs"] is None else CRS.from_string(header["crs"]),
        "transform": Affine(*header["transform"]),
        "width": header["width"],
        "height": header["height"],
    }


def _decode_header(header: Mapping[str, Any]) -> RasterMetadata:
    nodata = header["nodata"]
    if isinstance(nodata, str):
        nodata = {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf}[nodata]
    return RasterMetadata(
        **_grid_fields(header),
        count=header["count"],
        dtype=header["dtype"],
        nodata=nodata,
        band_descriptions=tuple(header["band_descriptions"]),
    )


@dataclass(frozen=True, eq=False)
class RasterTile:
    """An independently usable window. True in the per-band mask means usable."""

    data: NDArray[Any]
    valid: NDArray[np.bool_]
    metadata: RasterMetadata
    window: Window
    source_grid: SourceGrid
    bands: tuple[int, ...]
    tile_id: str
    provenance: TileProvenance | None = None

    def validate(self) -> None:
        """Check the payload, integral bounds and affine relationship before use."""
        m, w, grid = self.metadata, self.window, self.source_grid
        if not isinstance(self.tile_id, str) or not self.tile_id.strip():
            raise InvalidEOInputError("A tile needs a nonempty string ID")
        if not isinstance(m, RasterMetadata) or not isinstance(grid, SourceGrid):
            raise InvalidRasterMetadataError("Expected tile metadata and source grid")
        if not isinstance(w, Window) or any(
            type(x) is not int for x in (w.col_off, w.row_off, w.width, w.height)
        ):
            raise InvalidEOInputError("Tile window must have integer offsets and sizes")
        if (
            w.col_off < 0
            or w.row_off < 0
            or w.width != m.width
            or w.height != m.height
            or w.col_off + w.width > grid.width
            or w.row_off + w.height > grid.height
        ):
            raise InvalidRasterMetadataError("Window must match the tile and fit the source grid")
        expected = window_transform(w, grid.transform)
        if m.crs != grid.crs or m.transform != expected:
            raise InvalidRasterMetadataError(
                "Tile CRS or transform does not match the source window"
            )
        if (
            not isinstance(self.bands, tuple)
            or len(self.bands) != m.count
            or any(type(i) is not int or i < 1 for i in self.bands)
        ):
            raise InvalidEOInputError("Expected one 1-based band index per tile band")
        shape = (m.count, m.height, m.width)
        for array, dtype in ((self.data, np.dtype(m.dtype)), (self.valid, np.dtype(bool))):
            if (
                not isinstance(array, np.ndarray)
                or np.ma.isMaskedArray(array)
                or array.shape != shape
                or array.dtype != dtype
            ):
                raise InvalidEOInputError(
                    f"Expected an unmasked {dtype} tile array of shape {shape}"
                )
        p = self.provenance
        if p is not None and (
            not isinstance(p, TileProvenance)
            or any(
                not isinstance(values, tuple) or len(values) != m.count
                for values in (p.scales, p.offsets, p.units)
            )
            or not all(
                isinstance(x, (int, float)) and math.isfinite(x) for x in (*p.scales, *p.offsets)
            )
            or any(
                x is not None and not isinstance(x, str)
                for x in (p.sensor, p.acquired_at, *p.units)
            )
        ):
            raise InvalidRasterMetadataError("Invalid provenance for the tile bands")

    def to_dict(self) -> dict[str, Any]:
        """Serialize one tile to strict JSON-compatible fields, including its pixels."""
        self.validate()
        grid = self.source_grid
        little = self.data.dtype.newbyteorder("<")
        return {
            "version": 1,
            "tile_id": self.tile_id,
            "bands": list(self.bands),
            "window": list(self.window.flatten()),
            "metadata": self.metadata.to_dict(),
            "source_grid": {
                "crs": grid.crs.to_string() if grid.crs else None,
                "transform": list(grid.transform[:6]),
                "width": grid.width,
                "height": grid.height,
            },
            "provenance": asdict(self.provenance) if self.provenance else None,
            "data": base64.b64encode(self.data.astype(little, copy=False).tobytes()).decode(
                "ascii"
            ),
            "valid": base64.b64encode(np.packbits(self.valid)).decode("ascii"),
        }

    @classmethod
    def from_dict(cls, record: Mapping[str, Any]) -> "RasterTile":
        """Restore a version 1 tile with independent, writable arrays."""
        try:
            if type(record["version"]) is not int or record["version"] != 1:
                raise InvalidEOInputError("Unsupported tile version")
            m = _decode_header(record["metadata"])
            source = SourceGrid(**_grid_fields(record["source_grid"]))
            p = record["provenance"]
            provenance = (
                None
                if p is None
                else TileProvenance(
                    p["sensor"],
                    p["acquired_at"],
                    tuple(p["scales"]),
                    tuple(p["offsets"]),
                    tuple(p["units"]),
                )
            )
            shape = (m.count, m.height, m.width)
            encoded = base64.b64decode(record["data"], validate=True)
            data = np.frombuffer(encoded, dtype=np.dtype(m.dtype).newbyteorder("<")).reshape(shape)
            mask = base64.b64decode(record["valid"], validate=True)
            if len(mask) != (data.size + 7) // 8:
                raise InvalidEOInputError("Wrong length for the packed tile mask")
            valid = np.unpackbits(np.frombuffer(mask, dtype=np.uint8), count=data.size)
            tile = cls(
                data=data.astype(m.dtype),
                valid=valid.reshape(shape).astype(bool),
                metadata=m,
                window=Window(*record["window"]),
                source_grid=source,
                bands=tuple(record["bands"]),
                tile_id=record["tile_id"],
                provenance=provenance,
            )
            tile.validate()
            return tile
        except (KeyError, TypeError, ValueError, OverflowError, RasterioError) as exc:
            raise InvalidEOInputError("Malformed serialized raster tile") from exc
