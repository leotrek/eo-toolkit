"""Pixel values and grids: resampling, reprojection and reference-grid alignment."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
import rasterio
from _transform_fixtures import GRID, UTM33, WGS84, read_all
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import calculate_default_transform, reproject

from eo_toolkit.io import RasterMetadata, read_metadata
from eo_toolkit.preprocessing.transformations import transform_raster

WriteTif = Callable[..., Path]


def grid(**kwargs: object) -> RasterMetadata:
    base: dict[str, object] = {
        "crs": UTM33,
        "transform": GRID,
        "width": 4,
        "height": 4,
        "count": 1,
        "dtype": "uint8",
    }
    base.update(kwargs)
    return RasterMetadata(**base)  # type: ignore[arg-type]


def test_identity_reference_grid_reproduces_the_source(write_tif: WriteTif, tmp_path: Path) -> None:
    source = np.arange(1, 17, dtype="uint8").reshape(4, 4)
    path = write_tif(source, nodata=255)
    meta = transform_raster(
        path, tmp_path / "out.tif", target=grid(), resampling=Resampling.nearest
    )
    np.testing.assert_array_equal(read_all(tmp_path / "out.tif")[0], source)
    assert meta == read_metadata(path)


def test_nearest_upsampling_repeats_each_pixel(write_tif: WriteTif, tmp_path: Path) -> None:
    source = np.array([[1, 2], [3, 4]], dtype="uint8")
    path = write_tif(source, nodata=0)
    meta = transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=Resampling.nearest)
    expected = np.array([[1, 1, 2, 2], [1, 1, 2, 2], [3, 3, 4, 4], [3, 3, 4, 4]], dtype="uint8")
    np.testing.assert_array_equal(read_all(tmp_path / "out.tif")[0], expected)
    assert (meta.width, meta.height, meta.resolution) == (4, 4, (5.0, 5.0))
    assert meta.bounds == read_metadata(path).bounds
    assert meta.dtype == "uint8" and meta.nodata == 0


def test_average_downsampling_gives_block_means(write_tif: WriteTif, tmp_path: Path) -> None:
    source = np.array([[1, 3, 10, 10], [5, 7, 10, 30], [0, 0, 2, 2], [0, 4, 2, 2]], dtype="uint16")
    path = write_tif(source, nodata=65535)
    meta = transform_raster(
        path, tmp_path / "out.tif", resolution=20, resampling=Resampling.average
    )
    # hand-computed 2 x 2 block means
    expected = np.array([[4.0, 15.0], [1.0, 2.0]], dtype="float32")
    np.testing.assert_allclose(read_all(tmp_path / "out.tif")[0], expected)
    assert meta.dtype == "float32" and meta.nodata is not None and np.isnan(meta.nodata)


@pytest.mark.parametrize("method", [Resampling.bilinear, Resampling.cubic])
def test_constant_raster_stays_constant(
    write_tif: WriteTif, tmp_path: Path, method: Resampling
) -> None:
    path = write_tif(np.full((6, 6), 42, dtype="int16"), nodata=-1)
    transform_raster(path, tmp_path / "out.tif", resolution=4, resampling=method)
    out = read_all(tmp_path / "out.tif")[0]
    np.testing.assert_allclose(out[~np.isnan(out)], 42.0, atol=1e-4)


def test_bilinear_gradient_matches_direct_rasterio(write_tif: WriteTif, tmp_path: Path) -> None:
    source = np.add.outer(np.arange(8.0), np.arange(8.0) * 2).astype("float32")
    path = write_tif(source, nodata=-9999.0)
    meta = transform_raster(
        path, tmp_path / "out.tif", resolution=4, resampling=Resampling.bilinear
    )
    reference = np.full((meta.height, meta.width), np.nan, dtype="float32")
    reproject(
        source,
        reference,
        src_transform=GRID,
        src_crs=UTM33,
        src_nodata=-9999.0,
        dst_transform=meta.transform,
        dst_crs=UTM33,
        dst_nodata=np.nan,
        resampling=Resampling.bilinear,
    )
    out = read_all(tmp_path / "out.tif")[0]
    both = ~np.isnan(out) & ~np.isnan(reference)
    assert both.mean() > 0.8
    np.testing.assert_allclose(out[both], reference[both], atol=1e-4)


def test_reprojection_grid_matches_rasterio_control_values(
    write_tif: WriteTif, tmp_path: Path
) -> None:
    source = np.arange(100, dtype="uint8").reshape(10, 10)
    path = write_tif(source, nodata=255)
    meta = transform_raster(
        path, tmp_path / "out.tif", dst_crs="EPSG:4326", resampling=Resampling.nearest
    )
    with rasterio.open(path) as src:
        transform, width, height = calculate_default_transform(
            src.crs, WGS84, src.width, src.height, *src.bounds
        )
    assert meta.crs == WGS84
    assert (meta.width, meta.height) == (width, height)
    assert meta.transform.almost_equals(transform)
    reference = np.full((height, width), 255, dtype="uint8")
    reproject(
        source,
        reference,
        src_transform=GRID,
        src_crs=UTM33,
        src_nodata=255,
        dst_transform=transform,
        dst_crs=WGS84,
        dst_nodata=255,
        resampling=Resampling.nearest,
    )
    np.testing.assert_array_equal(read_all(tmp_path / "out.tif")[0], reference)


def test_categorical_output_creates_no_new_classes(write_tif: WriteTif, tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    classes = rng.choice(np.array([1, 4, 9], dtype="uint8"), size=(12, 12))
    classes[0:3, 0:3] = 255
    path = write_tif(classes, nodata=255)
    transform_raster(
        path,
        tmp_path / "out.tif",
        dst_crs="EPSG:4326",
        categorical=True,
        resampling=Resampling.nearest,
    )
    assert set(np.unique(read_all(tmp_path / "out.tif"))) <= {1, 4, 9, 255}


def test_nodata_island_stays_invalid(write_tif: WriteTif, tmp_path: Path) -> None:
    source = np.full((4, 4), 5, dtype="uint8")
    source[1, 2] = 200
    path = write_tif(source, nodata=200)
    transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=Resampling.nearest)
    out = read_all(tmp_path / "out.tif")[0]
    assert (out[2:4, 4:6] == 200).all()
    assert (out == 200).sum() == 4


def test_uncovered_destination_pixels_are_nodata(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.full((4, 4), 7, dtype="uint8"), nodata=255)
    target = grid(transform=from_origin(499_980, 4_000_060, 10, 10), width=8, height=8)
    transform_raster(path, tmp_path / "near.tif", target=target, resampling=Resampling.nearest)
    out = read_all(tmp_path / "near.tif")[0]
    assert (out[2:6, 2:6] == 7).all()
    assert (out[:2] == 255).all() and (out[:, :2] == 255).all() and (out[6:] == 255).all()
    transform_raster(path, tmp_path / "bil.tif", target=target, resampling=Resampling.bilinear)
    cont = read_all(tmp_path / "bil.tif")[0]
    assert np.isnan(cont[0]).all() and np.isnan(cont[:, 7]).all()
    assert not np.isnan(cont[3:5, 3:5]).any()


def test_internal_mask_becomes_nodata(write_tif: WriteTif, tmp_path: Path) -> None:
    source = np.arange(1, 17, dtype="uint8").reshape(4, 4)
    mask = np.ones((4, 4), dtype=bool)
    mask[1, 1] = False
    path = write_tif(source, internal_mask=mask)
    transform_raster(
        path, tmp_path / "near.tif", target=grid(), dst_nodata=99, resampling=Resampling.nearest
    )
    near = read_all(tmp_path / "near.tif")[0]
    assert near[1, 1] == 99 and (near[mask] == source[mask]).all()
    transform_raster(path, tmp_path / "bil.tif", target=grid(), resampling=Resampling.bilinear)
    assert np.isnan(read_all(tmp_path / "bil.tif")[0][1, 1])


def test_integer_source_without_nodata_uses_explicit_dst_nodata(
    write_tif: WriteTif, tmp_path: Path
) -> None:
    path = write_tif(np.full((4, 4), 3, dtype="uint8"))
    target = grid(transform=from_origin(499_990, 4_000_040, 10, 10), width=5)
    meta = transform_raster(
        path, tmp_path / "out.tif", target=target, dst_nodata=250, resampling=Resampling.nearest
    )
    out = read_all(tmp_path / "out.tif")[0]
    assert meta.nodata == 250 and (out[:, 0] == 250).all() and (out[:, 1:] == 3).all()


def test_float_source_without_nodata_uses_nan(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.full((4, 4), 1.5, dtype="float32"))
    target = grid(transform=from_origin(499_990, 4_000_040, 10, 10), width=5, dtype="float32")
    meta = transform_raster(
        path, tmp_path / "out.tif", target=target, resampling=Resampling.nearest
    )
    out = read_all(tmp_path / "out.tif")[0]
    assert meta.nodata is not None and np.isnan(meta.nodata)
    assert np.isnan(out[:, 0]).all() and (out[:, 1:] == 1.5).all()


def test_bands_order_and_descriptions_are_preserved(write_tif: WriteTif, tmp_path: Path) -> None:
    data = np.stack([np.full((4, 4), v, dtype="uint16") for v in (10, 20, 30)])
    path = write_tif(data, nodata=0, descriptions=("red", "green", "blue"))
    meta = transform_raster(
        path, tmp_path / "out.tif", resolution=20, resampling=Resampling.nearest
    )
    out = read_all(tmp_path / "out.tif")
    assert meta.count == 3 and meta.band_descriptions == ("red", "green", "blue")
    assert [int(band[0, 0]) for band in out] == [10, 20, 30]


def test_all_invalid_source_gives_all_nodata(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.full((4, 4), 255, dtype="uint8"), nodata=255)
    transform_raster(path, tmp_path / "out.tif", resolution=5, resampling=Resampling.nearest)
    assert (read_all(tmp_path / "out.tif") == 255).all()


def test_returned_metadata_round_trips(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.ones((6, 6), dtype="uint8"), nodata=0)
    meta = transform_raster(
        path, tmp_path / "out.tif", dst_crs=WGS84, resolution=0.0001, resampling=Resampling.nearest
    )
    assert meta == read_metadata(tmp_path / "out.tif")
    assert meta.resolution == pytest.approx((0.0001, 0.0001))
