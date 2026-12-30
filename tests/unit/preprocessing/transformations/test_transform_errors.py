"""Invalid requests fail clearly and never leave or overwrite outputs."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from _transform_fixtures import GRID, UTM33, WGS84
from affine import Affine
from rasterio.enums import Resampling
from rasterio.transform import from_origin

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.io import RasterMetadata
from eo_toolkit.preprocessing.transformations import transform, transform_raster

WriteTif = Callable[..., Path]
NEAREST = Resampling.nearest


@pytest.fixture
def source(write_tif: WriteTif) -> Path:
    return write_tif(np.arange(16, dtype="uint8").reshape(4, 4), nodata=255)


def target(**kwargs: Any) -> RasterMetadata:
    base: dict[str, Any] = {
        "crs": UTM33,
        "transform": GRID,
        "width": 4,
        "height": 4,
        "count": 1,
        "dtype": "uint8",
    }
    base.update(kwargs)
    return RasterMetadata(**base)


def test_missing_source_crs_fails(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.ones((4, 4), dtype="uint8"), crs=None, nodata=0)
    with pytest.raises(InvalidRasterMetadataError, match="no CRS"):
        transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=NEAREST)


def test_rotated_source_is_rejected(write_tif: WriteTif, tmp_path: Path) -> None:
    rotated = GRID @ Affine.rotation(15)
    path = write_tif(np.ones((4, 4), dtype="uint8"), transform=rotated, nodata=0)
    with pytest.raises(InvalidRasterMetadataError, match="Rotated"):
        transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=NEAREST)


def test_rotated_target_is_rejected(source: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidRasterMetadataError, match="Rotated"):
        transform_raster(
            source,
            tmp_path / "out.tif",
            target=target(transform=GRID @ Affine.rotation(10)),
            resampling=NEAREST,
        )


def test_target_without_crs_fails(source: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidRasterMetadataError, match="Target grid has no CRS"):
        transform_raster(source, tmp_path / "o.tif", target=target(crs=None), resampling=NEAREST)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"target": target(), "resolution": 5}, "not both"),
        ({"target": target(), "dst_crs": WGS84}, "does not match"),
        ({}, "Define the destination"),
    ],
)
def test_conflicting_or_missing_grid_definitions(
    source: Path, tmp_path: Path, kwargs: dict[str, Any], message: str
) -> None:
    with pytest.raises(InvalidEOInputError, match=message):
        transform_raster(source, tmp_path / "out.tif", resampling=NEAREST, **kwargs)


def test_matching_dst_crs_with_target_is_allowed(source: Path, tmp_path: Path) -> None:
    meta = transform_raster(
        source, tmp_path / "out.tif", target=target(), dst_crs="EPSG:32633", resampling=NEAREST
    )
    assert meta.crs == UTM33


@pytest.mark.parametrize("resolution", [0, -5, float("nan"), float("inf"), (10,), True, (5, 0)])
def test_invalid_resolution(source: Path, tmp_path: Path, resolution: Any) -> None:
    with pytest.raises(InvalidEOInputError, match="Resolution"):
        transform_raster(source, tmp_path / "out.tif", resolution=resolution, resampling=NEAREST)


def test_invalid_crs(source: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidEOInputError, match="Invalid destination CRS"):
        transform_raster(source, tmp_path / "out.tif", dst_crs="EPSG:999999", resampling=NEAREST)


@pytest.mark.parametrize("limit", [0, -1, 1.5, True, "64"])
def test_invalid_memory_limit(source: Path, tmp_path: Path, limit: Any) -> None:
    with pytest.raises(InvalidEOInputError, match="warp_mem_limit_mb"):
        transform_raster(
            source, tmp_path / "out.tif", resolution=5, resampling=NEAREST, warp_mem_limit_mb=limit
        )


@pytest.mark.parametrize("method", [Resampling.lanczos, Resampling.mode, "nearest", None])
def test_unsupported_resampling(source: Path, tmp_path: Path, method: Any) -> None:
    with pytest.raises(InvalidEOInputError, match="Resampling must be one of"):
        transform_raster(source, tmp_path / "out.tif", resolution=5, resampling=method)


def test_categorical_allows_nearest_only(source: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidEOInputError, match="nearest"):
        transform_raster(
            source,
            tmp_path / "out.tif",
            resolution=5,
            categorical=True,
            resampling=Resampling.bilinear,
        )


def test_categorical_requires_integer_dtype(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.ones((4, 4), dtype="float32"), nodata=-1.0)
    with pytest.raises(InvalidEOInputError, match="integer dtype"):
        transform_raster(
            path, tmp_path / "out.tif", resolution=5, categorical=True, resampling=NEAREST
        )


def test_existing_destination_is_refused_and_untouched(source: Path, tmp_path: Path) -> None:
    existing = tmp_path / "out.tif"
    existing.write_bytes(b"keep me")
    with pytest.raises(InvalidEOInputError, match="already exists"):
        transform_raster(source, existing, resolution=5, resampling=NEAREST)
    assert existing.read_bytes() == b"keep me"


def test_missing_output_folder(source: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidEOInputError, match="folder does not exist"):
        transform_raster(source, tmp_path / "no" / "out.tif", resolution=5, resampling=NEAREST)


def test_missing_source_file(tmp_path: Path) -> None:
    with pytest.raises(InvalidEOInputError, match="does not exist"):
        transform_raster(
            tmp_path / "nope.tif", tmp_path / "o.tif", resolution=5, resampling=NEAREST
        )


def test_target_outside_the_source_fails(source: Path, tmp_path: Path) -> None:
    far = target(transform=from_origin(900_000, 4_500_000, 10, 10))
    with pytest.raises(InvalidEOInputError, match="does not overlap"):
        transform_raster(source, tmp_path / "out.tif", target=far, resampling=NEAREST)
    assert not (tmp_path / "out.tif").exists()


def test_integer_source_without_nodata_needs_dst_nodata(
    write_tif: WriteTif, tmp_path: Path
) -> None:
    path = write_tif(np.ones((4, 4), dtype="uint8"))
    with pytest.raises(InvalidEOInputError, match="pass dst_nodata"):
        transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=NEAREST)


def test_internal_mask_without_nodata_needs_dst_nodata(write_tif: WriteTif, tmp_path: Path) -> None:
    mask = np.ones((4, 4), dtype=bool)
    mask[0, 0] = False
    path = write_tif(np.ones((4, 4), dtype="float32"), internal_mask=mask)
    with pytest.raises(InvalidEOInputError, match="internal mask"):
        transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=NEAREST)


def test_dst_nodata_colliding_with_valid_values_fails(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.array([[0, 1], [2, 3]], dtype="uint8"))
    with pytest.raises(InvalidEOInputError, match="used by valid source pixels"):
        transform_raster(path, tmp_path / "out.tif", resolution=5, dst_nodata=0, resampling=NEAREST)


def test_masked_pixels_do_not_count_as_collisions(write_tif: WriteTif, tmp_path: Path) -> None:
    mask = np.array([[False, True], [True, True]])
    path = write_tif(np.array([[0, 1], [2, 3]], dtype="uint8"), internal_mask=mask)
    meta = transform_raster(
        path, tmp_path / "out.tif", resolution=5, dst_nodata=0, resampling=NEAREST
    )
    assert meta.nodata == 0


def test_dst_nodata_outside_dtype_range_fails(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.ones((4, 4), dtype="uint8"))
    with pytest.raises(InvalidRasterMetadataError, match="integer dtype range"):
        transform_raster(
            path, tmp_path / "out.tif", resolution=5, dst_nodata=300, resampling=NEAREST
        )


def test_continuous_output_rejects_numeric_dst_nodata(source: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidEOInputError, match="NaN nodata"):
        transform_raster(
            source,
            tmp_path / "out.tif",
            resolution=5,
            dst_nodata=-9999.0,
            resampling=Resampling.cubic,
        )


def test_partial_output_is_removed_on_failure(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_src: Any, destination: Path, **_kwargs: Any) -> None:
        Path(destination).write_bytes(b"partial")
        raise GeospatialProcessingError("disk full")

    monkeypatch.setattr(transform, "warp_to_file", broken)
    with pytest.raises(GeospatialProcessingError, match="disk full"):
        transform_raster(source, tmp_path / "out.tif", resolution=5, resampling=NEAREST)
    assert not (tmp_path / "out.tif").exists()
