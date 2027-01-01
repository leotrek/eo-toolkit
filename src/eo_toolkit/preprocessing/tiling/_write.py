"""One-pass reconstruction with a disk-backed per-band coverage ledger."""

import math
import os
import sqlite3
from collections.abc import Iterable
from contextlib import ExitStack, closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

import numpy as np
import rasterio
from rasterio.dtypes import check_dtype
from rasterio.errors import RasterioError

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
    UnsupportedDataFormatError,
)
from eo_toolkit.io import RasterMetadata

from ._read import local_path
from ._tile import RasterTile, SourceGrid, TileProvenance

Aggregation = Literal["error", "first", "last", "mean"]


@dataclass(frozen=True)
class ReconstructionResult:
    """Output metadata and disjoint missing-pixel counts in output band order."""

    metadata: RasterMetadata
    uncovered: tuple[int, ...]
    covered_invalid: tuple[int, ...]


def _check_target(target: RasterMetadata, aggregation: Aggregation, categorical: bool) -> None:
    if aggregation not in ("error", "first", "last", "mean") or type(categorical) is not bool:
        raise InvalidEOInputError("Invalid aggregation or categorical flag")
    if not isinstance(target, RasterMetadata) or not target.crs:
        raise InvalidRasterMetadataError("An explicit target grid with a CRS is required")
    dtype = np.dtype(target.dtype)
    if dtype.kind not in "iuf" or not dtype.isnative or not check_dtype(dtype.name):
        raise UnsupportedDataFormatError("Expected a native, real GeoTIFF dtype")
    if aggregation == "mean" and (categorical or dtype.kind != "f"):
        raise InvalidEOInputError("Mean requires a continuous floating-point product")
    nd = target.nodata
    if nd is not None and math.isfinite(nd):
        # The GTiff nodata interface uses a double even for integer data.
        if float(nd) != nd or dtype.type(nd).item() != nd:
            raise InvalidRasterMetadataError("Target nodata must be exactly representable")


def _add(
    tile: RasterTile,
    pixels: rasterio.io.DatasetWriter,
    coverage: rasterio.io.DatasetWriter,
    aggregation: Aggregation,
) -> None:
    """State 0 = uncovered, 1 = covered but invalid, >=2 = valid (1 + count for mean)."""
    state = coverage.read(window=tile.window)
    usable = np.isfinite(tile.data)
    usable &= tile.valid
    if tile.metadata.nodata is not None:
        usable &= tile.data != tile.metadata.nodata
    if aggregation == "error" and np.any(usable & (state > 1)):
        raise InvalidEOInputError("Multiple valid samples at the same band and pixel")
    if aggregation == "first":
        usable &= state <= 1

    current = pixels.read(window=tile.window)
    np.maximum(state, 1, out=state)
    if aggregation == "mean":
        if np.any(usable & (state == np.iinfo(np.uint32).max)):
            raise GeospatialProcessingError("Too many overlapping samples for a pixel")
        with np.errstate(over="raise", invalid="raise"):
            np.add(current, tile.data, out=current, where=usable)
        state += usable
    else:
        np.copyto(current, tile.data, where=usable)
        state[usable] = 2
    pixels.write(current, window=tile.window)
    coverage.write(state, window=tile.window)


def _accumulate(
    tiles: Iterable[RasterTile],
    target: RasterMetadata,
    aggregation: Aggregation,
    ids: sqlite3.Connection,
    pixels: rasterio.io.DatasetWriter,
    coverage: rasterio.io.DatasetWriter,
) -> TileProvenance | None:
    grid = SourceGrid.from_metadata(target)
    descriptions = target.band_descriptions or (None,) * target.count
    signature = None
    ids.execute("CREATE TABLE tiles (id TEXT PRIMARY KEY) WITHOUT ROWID")
    with ExitStack() as stack:
        try:
            stream = iter(tiles)
        except TypeError as exc:
            raise InvalidEOInputError("Expected an iterable of tiles") from exc
        close = getattr(stream, "close", None)
        if callable(close):
            stack.callback(close)
        for tile in stream:
            if not isinstance(tile, RasterTile):
                raise InvalidEOInputError("Expected RasterTile inputs")
            tile.validate()
            m = tile.metadata
            if tile.source_grid != grid:
                raise InvalidRasterMetadataError("Tile belongs to another source grid")
            if (
                m.count != target.count
                or np.dtype(m.dtype) != np.dtype(target.dtype)
                or (m.band_descriptions or (None,) * m.count) != descriptions
            ):
                raise InvalidRasterMetadataError(
                    "Tile bands and dtype must match the target product"
                )
            # NaN sentinels must compare equal across independently decoded records.
            nd = m.nodata
            current = (
                tile.bands,
                tile.provenance,
                "NaN" if nd is not None and math.isnan(nd) else nd,
            )
            if signature is None:
                signature = current
            elif signature != current:
                raise InvalidRasterMetadataError(
                    "Inconsistent band order, provenance or tile nodata"
                )
            try:
                ids.execute("INSERT INTO tiles VALUES (?)", (tile.tile_id,))
            except sqlite3.IntegrityError as exc:
                raise InvalidEOInputError("Duplicate tile ID") from exc
            _add(tile, pixels, coverage, aggregation)
            del tile  # Release this payload before requesting the next one.
    if signature is None:
        raise InvalidEOInputError("Cannot reconstruct an empty tile stream")
    return signature[1]


def _finish(
    pixels: rasterio.io.DatasetWriter,
    coverage: rasterio.io.DatasetWriter,
    output: rasterio.io.DatasetWriter,
    target: RasterMetadata,
    mean: bool,
) -> ReconstructionResult:
    uncovered = np.zeros(target.count, dtype=np.int64)
    invalid = np.zeros_like(uncovered)
    # Scan storage blocks, including blocks untouched by any input window.
    for _, window in coverage.block_windows(1):
        state = coverage.read(window=window)
        uncovered += np.count_nonzero(state == 0, axis=(1, 2))
        invalid += np.count_nonzero(state == 1, axis=(1, 2))
        good = state > 1
        values = pixels.read(window=window)
        if mean:
            np.subtract(state, 1, out=state, where=good)
            with np.errstate(over="raise", invalid="raise"):
                np.divide(values, state, out=values, where=good)
                values = values.astype(target.dtype)
        if target.nodata is not None:
            if np.any(good & (values == target.nodata)):
                raise InvalidRasterMetadataError("A valid output value collides with target nodata")
            values[~good] = target.nodata
        elif not np.all(good):
            raise InvalidRasterMetadataError("Missing or invalid pixels require target nodata")
        output.write(values, window=window)
    return ReconstructionResult(target, tuple(map(int, uncovered)), tuple(map(int, invalid)))


def _tags(output: rasterio.io.DatasetWriter, source: TileProvenance | None) -> None:
    if source is not None:
        output.scales = source.scales
        output.offsets = source.offsets
        output.units = source.units
        if source.sensor:
            output.update_tags(SENSOR_ID=source.sensor)
        if source.acquired_at:
            output.update_tags(ACQUISITION_TIME=source.acquired_at)


def reconstruct_tiles(
    tiles: Iterable[RasterTile],
    destination: str | os.PathLike[str],
    *,
    target: RasterMetadata,
    aggregation: Aggregation = "error",
    categorical: bool = False,
) -> ReconstructionResult:
    """Write a new local GeoTIFF from a single pass over the tiles.

    Only valid samples compete. First/last refer to iteration order. Mean requires
    floating-point continuous tiles. A repeated tile ID always raises. Publication
    is a no-overwrite hard link after all datasets and the iterator have closed.
    """
    _check_target(target, aggregation, categorical)
    path = local_path(destination)
    if not path.parent.is_dir() or any(
        os.path.lexists(str(path) + suffix) for suffix in ("", ".msk", ".aux.xml", ".ovr")
    ):
        raise InvalidEOInputError("Choose a new destination in an existing local directory")
    mean = aggregation == "mean"
    profile: dict[str, Any] = {
        "driver": "GTiff",
        "width": target.width,
        "height": target.height,
        "crs": target.crs,
        "transform": target.transform,
        "count": target.count,
        "tiled": True,
        "blockxsize": 128,
        "blockysize": 128,
        "BIGTIFF": "IF_SAFER",
    }
    dtype = np.dtype(target.dtype).name
    try:
        with TemporaryDirectory(dir=path.parent, prefix=".tiling-") as directory:
            tmp = Path(directory)
            staged = tmp / "output.tif"
            with (
                rasterio.Env(GDAL_CACHEMAX=16 * 1024 * 1024),
                closing(sqlite3.connect(tmp / "ids.db")) as ids,
                rasterio.open(
                    tmp / "pixels.tif",
                    "w+",
                    dtype="float64" if mean else dtype,
                    sparse_ok=True,
                    **profile,
                ) as pixels,
                rasterio.open(
                    tmp / "coverage.tif",
                    "w+",
                    dtype="uint32" if mean else "uint8",
                    sparse_ok=True,
                    **profile,
                ) as coverage,
            ):
                source = _accumulate(tiles, target, aggregation, ids, pixels, coverage)
                with rasterio.open(
                    staged, "w", dtype=dtype, nodata=target.nodata, **profile
                ) as out:
                    if target.band_descriptions:
                        out.descriptions = target.band_descriptions
                    _tags(out, source)
                    result = _finish(pixels, coverage, out, target, mean)
            os.link(staged, path)
            return result
    except (OSError, sqlite3.Error, RasterioError, FloatingPointError, ValueError) as exc:
        raise GeospatialProcessingError("Could not reconstruct the GeoTIFF") from exc
