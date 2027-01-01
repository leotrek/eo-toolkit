"""Read clipped windows from one open GeoTIFF."""

from collections.abc import Generator, Sequence
from dataclasses import replace
from os import PathLike
from pathlib import Path

import numpy as np
import rasterio
from rasterio.errors import RasterioError
from rasterio.windows import Window

from eo_toolkit.exceptions import GeospatialProcessingError, InvalidEOInputError
from eo_toolkit.io import RasterMetadata, metadata_from_dataset, open_geotiff

from ._tile import RasterTile, SourceGrid, TileProvenance


def local_path(path: str | PathLike[str]) -> Path:
    """Reject remote/VSI inputs before an exception can echo a signed URL."""
    try:
        local = Path(path)
    except TypeError as exc:
        raise InvalidEOInputError("Expected a local path") from exc
    if "://" in str(path) or str(local).startswith("/vsi") or "?" in str(local):
        raise InvalidEOInputError("Expected a local GeoTIFF path")
    return local


def _pair(value: tuple[int, int]) -> bool:
    return isinstance(value, tuple) and len(value) == 2 and all(type(x) is int for x in value)


def _windows(
    source: RasterMetadata, size: tuple[int, int], overlap: tuple[int, int]
) -> Generator[Window, None, None]:
    rows, cols = size
    for y in range(0, source.height, rows - overlap[0]):
        for x in range(0, source.width, cols - overlap[1]):
            yield Window(x, y, min(cols, source.width - x), min(rows, source.height - y))
            if x + cols >= source.width:
                break
        if y + rows >= source.height:
            break


def _read(
    dataset: rasterio.io.DatasetReader,
    metadata: RasterMetadata,
    window: Window,
    bands: tuple[int, ...],
    provenance: TileProvenance,
    grid: SourceGrid,
) -> RasterTile:
    try:
        pixels = dataset.read(indexes=bands, window=window, masked=True)
    except (RasterioError, OSError, ValueError) as exc:
        raise GeospatialProcessingError("Cannot read the requested GeoTIFF window") from exc
    valid = ~np.ma.getmaskarray(pixels)
    if metadata.nodata is not None:
        valid &= pixels.data != metadata.nodata
    valid &= np.isfinite(pixels.data)
    tile = replace(
        metadata,
        width=window.width,
        height=window.height,
        transform=dataset.window_transform(window),
        count=len(bands),
        band_descriptions=tuple(metadata.band_descriptions[i - 1] for i in bands),
    )
    return RasterTile(
        pixels.data,
        valid,
        tile,
        window,
        grid,
        bands,
        f"{window.row_off}:{window.col_off}:{window.height}:{window.width}",
        provenance,
    )


def iter_tiles(
    path: str | PathLike[str],
    *,
    tile_size: tuple[int, int],
    overlap: tuple[int, int] = (0, 0),
    bands: Sequence[int] | None = None,
) -> Generator[RasterTile, None, None]:
    """Yield row-major tiles in one-based band order. Sizes are (height, width).

    Edges are clipped. Use contextlib.closing when stopping before exhaustion.
    """
    if not _pair(tile_size) or min(tile_size) <= 0:
        raise InvalidEOInputError("tile_size must be two positive integers")
    if not _pair(overlap) or any(not 0 <= overlap[i] < tile_size[i] for i in (0, 1)):
        raise InvalidEOInputError("Each overlap must be nonnegative and smaller than its tile size")
    with open_geotiff(local_path(path)) as dataset:
        source = metadata_from_dataset(dataset)
        if bands is not None and not isinstance(bands, Sequence):
            raise InvalidEOInputError("Expected a sequence of band numbers")
        order = tuple(dataset.indexes if bands is None else bands)
        if not order or any(type(i) is not int or i not in dataset.indexes for i in order):
            raise InvalidEOInputError("Band indexes must be 1-based and present in the source")
        tags = dataset.tags()
        provenance = TileProvenance(
            tags.get("SENSOR_ID") or tags.get("SENSOR"),
            tags.get("ACQUISITION_TIME") or tags.get("TIFFTAG_DATETIME"),
            tuple(dataset.scales[i - 1] for i in order),
            tuple(dataset.offsets[i - 1] for i in order),
            tuple(dataset.units[i - 1] for i in order),
        )
        grid = SourceGrid.from_metadata(source)
        for window in _windows(source, tile_size, overlap):
            yield _read(dataset, source, window, order, provenance, grid)
