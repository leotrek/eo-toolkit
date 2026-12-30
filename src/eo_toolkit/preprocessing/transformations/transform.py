"""Resampling, reprojection and reference-grid alignment for local GeoTIFFs (#9)."""

import math
from collections.abc import Sequence
from os import PathLike
from pathlib import Path

import numpy as np
from affine import Affine
from rasterio.crs import CRS
from rasterio.enums import MaskFlags, Resampling
from rasterio.errors import CRSError, RasterioError
from rasterio.warp import calculate_default_transform, transform_bounds

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.io import RasterMetadata, open_geotiff, read_metadata
from eo_toolkit.preprocessing.transformations._warp import (
    nodata_collides,
    strip_rows,
    warp_to_file,
)

PathInput = str | PathLike[str]

SUPPORTED_RESAMPLING: tuple[Resampling, ...] = (
    Resampling.nearest,
    Resampling.bilinear,
    Resampling.cubic,
    Resampling.average,
)
"""Resampling methods accepted by :func:`transform_raster`."""

CONTINUOUS_DTYPE = "float32"
"""Output dtype for bilinear, cubic and average resampling (nodata NaN)."""


def _is_rotated(transform: Affine) -> bool:
    return transform.b != 0 or transform.d != 0


def _parse_crs(value: CRS | str | int) -> CRS:
    try:
        crs = CRS.from_user_input(value)
    except (CRSError, TypeError, ValueError) as exc:
        raise InvalidEOInputError(f"Invalid destination CRS: {value!r}") from exc
    return crs


def _parse_resolution(value: float | Sequence[float]) -> tuple[float, float]:
    if isinstance(value, bool):
        raise InvalidEOInputError("Resolution must be a positive number or (x, y) pair")
    pair: tuple[float, float]
    if isinstance(value, (int, float)):
        pair = (float(value), float(value))
    else:
        items = list(value)
        if len(items) != 2 or any(isinstance(v, bool) for v in items):
            raise InvalidEOInputError("Resolution must be a positive number or (x, y) pair")
        pair = (float(items[0]), float(items[1]))
    if not all(math.isfinite(v) and v > 0 for v in pair):
        raise InvalidEOInputError("Resolution must be finite and positive")
    return pair


def _check_resampling(resampling: Resampling, categorical: bool) -> None:
    if not isinstance(resampling, Resampling) or resampling not in SUPPORTED_RESAMPLING:
        names = ", ".join(r.name for r in SUPPORTED_RESAMPLING)
        raise InvalidEOInputError(f"Resampling must be one of: {names}")
    if categorical and resampling is not Resampling.nearest:
        raise InvalidEOInputError("Categorical rasters may only use nearest resampling")


def transform_raster(
    source: PathInput,
    destination: PathInput,
    *,
    resampling: Resampling,
    target: RasterMetadata | None = None,
    dst_crs: CRS | str | int | None = None,
    resolution: float | Sequence[float] | None = None,
    categorical: bool = False,
    dst_nodata: float | int | None = None,
    warp_mem_limit_mb: int = 64,
) -> RasterMetadata:
    """Resample, reproject or align a local GeoTIFF onto a new grid with GDAL.

    Define the destination grid in exactly one way:

    * ``target``: an explicit reference grid; its CRS, transform, width and
      height are used (its count, dtype and nodata are ignored). ``dst_crs`` may
      be given only if it equals ``target.crs``; ``resolution`` may not be given.
    * ``dst_crs`` and/or ``resolution``: the grid is computed with
      ``rasterio.warp.calculate_default_transform``. Resolution alone resamples
      in the source CRS; resolution is in destination CRS units.

    ``resampling`` is required: nearest, bilinear, cubic or average.
    Nearest keeps the source dtype. Bilinear, cubic and average write float32
    with NaN nodata. ``categorical=True`` allows nearest only, requires an
    integer dtype and guarantees no new class values.

    Destination nodata: pixels with no valid source pixel (source nodata,
    internal mask or outside the source footprint) become nodata. For nearest
    output the source nodata is kept; integer sources without numeric nodata,
    and any source with an internal mask but no nodata, need an explicit
    ``dst_nodata`` that no valid source pixel uses. Float sources without
    nodata use NaN. Zero is never assumed to be missing data.

    Rotated or sheared source/target grids, sources without a CRS, existing
    destinations and targets that do not overlap the source are rejected.
    Memory: the destination is written in strips sized from
    ``warp_mem_limit_mb``, which is also GDAL's warp memory limit.
    On failure a partially written destination is removed.

    Returns the metadata of the written GeoTIFF.
    """
    _check_resampling(resampling, categorical)
    if type(warp_mem_limit_mb) is not int or warp_mem_limit_mb <= 0:
        raise InvalidEOInputError("warp_mem_limit_mb must be a positive integer")
    if target is not None and resolution is not None:
        raise InvalidEOInputError("Give either a target grid or a resolution, not both")
    if target is None and dst_crs is None and resolution is None:
        raise InvalidEOInputError("Define the destination with target, dst_crs or resolution")
    out_path = Path(destination)
    if out_path.exists():
        raise InvalidEOInputError(f"Output already exists: {destination}")
    if not out_path.parent.is_dir():
        raise InvalidEOInputError(f"Output folder does not exist: {out_path.parent}")

    with open_geotiff(source) as src:
        if src.crs is None:
            raise InvalidRasterMetadataError("Source has no CRS; it will not be guessed")
        if _is_rotated(src.transform):
            raise InvalidRasterMetadataError("Rotated or sheared source grids are not supported")
        src_meta = read_metadata(source)
        src_dtype = np.dtype(src_meta.dtype)
        if categorical and src_dtype.kind not in "ui":
            raise InvalidEOInputError("Categorical rasters must have an integer dtype")

        # destination grid
        if target is not None:
            if target.crs is None:
                raise InvalidRasterMetadataError("Target grid has no CRS")
            if dst_crs is not None and _parse_crs(dst_crs) != target.crs:
                raise InvalidEOInputError("dst_crs does not match the target grid's CRS")
            if _is_rotated(target.transform):
                raise InvalidRasterMetadataError(
                    "Rotated or sheared target grids are not supported"
                )
            out_crs, out_transform = target.crs, target.transform
            width, height = target.width, target.height
        else:
            out_crs = _parse_crs(dst_crs) if dst_crs is not None else src.crs
            res = _parse_resolution(resolution) if resolution is not None else None
            try:
                out_transform, w, h = calculate_default_transform(
                    src.crs, out_crs, src.width, src.height, *src.bounds, resolution=res
                )
            except (RasterioError, CRSError, ValueError) as exc:
                raise GeospatialProcessingError(f"Cannot compute destination grid: {exc}") from exc
            if w is None or h is None or w <= 0 or h <= 0:
                raise GeospatialProcessingError("Computed destination grid is empty")
            width, height = int(w), int(h)

        # the destination must overlap the source footprint
        try:
            left, bottom, right, top = transform_bounds(src.crs, out_crs, *src.bounds)
        except (RasterioError, CRSError, ValueError) as exc:
            raise GeospatialProcessingError(f"Cannot transform source bounds: {exc}") from exc
        grid = RasterMetadata(
            crs=out_crs,
            transform=out_transform,
            width=width,
            height=height,
            count=1,
            dtype="uint8",
        )
        g = grid.bounds
        if not (left < g.right and right > g.left and bottom < g.top and top > g.bottom):
            raise InvalidEOInputError("The destination grid does not overlap the source")

        # output dtype and nodata
        if resampling is Resampling.nearest:
            work_dtype = src_meta.dtype
            has_internal_mask = any(MaskFlags.per_dataset in flags for flags in src.mask_flag_enums)
            if dst_nodata is None:
                if src_meta.nodata is not None:
                    dst_nodata = src_meta.nodata
                elif has_internal_mask:
                    raise InvalidEOInputError(
                        "Source has an internal mask but no nodata; pass dst_nodata"
                    )
                elif src_dtype.kind == "f":
                    dst_nodata = float("nan")
                else:
                    raise InvalidEOInputError(
                        "Integer source has no nodata value; pass dst_nodata explicitly"
                    )
            elif dst_nodata != src_meta.nodata:
                rows = strip_rows(src.width, src.count, work_dtype, warp_mem_limit_mb, src.height)
                if nodata_collides(src, dst_nodata, rows):
                    raise InvalidEOInputError(
                        f"dst_nodata {dst_nodata} is used by valid source pixels"
                    )
        else:
            work_dtype = CONTINUOUS_DTYPE
            if dst_nodata is not None and not (
                isinstance(dst_nodata, float) and math.isnan(dst_nodata)
            ):
                raise InvalidEOInputError(
                    "Continuous (bilinear/cubic/average) output uses float32 with NaN nodata"
                )
            dst_nodata = float("nan")

        # validates dst_nodata against the output dtype before anything is written
        RasterMetadata(
            crs=out_crs,
            transform=out_transform,
            width=width,
            height=height,
            count=src.count,
            dtype=work_dtype,
            nodata=dst_nodata,
        )

        try:
            warp_to_file(
                src,
                out_path,
                dst_crs=out_crs,
                dst_transform=out_transform,
                width=width,
                height=height,
                resampling=resampling,
                work_dtype=work_dtype,
                dst_nodata=dst_nodata,
                warp_mem_limit_mb=warp_mem_limit_mb,
            )
        except BaseException:
            out_path.unlink(missing_ok=True)
            raise
    return read_metadata(out_path)
