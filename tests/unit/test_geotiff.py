from dataclasses import replace

import numpy as np
import pytest
import rasterio
from rasterio.windows import Window

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
    UnsupportedDataFormatError,
)
from eo_toolkit.io import open_geotiff, read_geotiff, read_metadata, write_geotiff


def test_roundtrip(raster):
    path, expected, metadata = raster
    actual, result = read_geotiff(path)
    np.testing.assert_array_equal(actual, expected)
    assert result == metadata
    with open_geotiff(path) as dataset:
        assert not dataset.closed
    assert dataset.closed


def test_bands_and_window(raster, tmp_path):
    path, data, metadata = raster
    selected, result = read_geotiff(path, bands=[3, 1], window=Window(1, 1, 3, 2))
    np.testing.assert_array_equal(selected, data[[2, 0], 1:3, 1:4])
    assert result.transform == metadata.transform * rasterio.Affine.translation(1, 1)
    assert result.band_descriptions == ("blue", "red")
    output = tmp_path / "window.tif"
    write_geotiff(output, selected, result)
    assert read_metadata(output) == result


def test_nodata_mask(raster):
    data, metadata = read_geotiff(raster[0], masked=True)
    assert data.mask[0, 0, 0]
    assert data.mask.sum() == 1
    assert metadata.nodata == -999


@pytest.mark.parametrize("bands", [[], [0], [4], [1.5]])
def test_invalid_bands(raster, bands):
    with pytest.raises(InvalidEOInputError):
        read_geotiff(raster[0], bands=bands)


@pytest.mark.parametrize(
    "window", [Window(-1, 0, 2, 2), Window(0, 0, 6, 2), Window(0, 0, 0, 1), Window(0.5, 0, 2, 2)]
)
def test_invalid_windows(raster, window):
    with pytest.raises(InvalidEOInputError):
        read_geotiff(raster[0], window=window)


def test_invalid_files(tmp_path):
    with pytest.raises(InvalidEOInputError):
        read_metadata(tmp_path / "missing.tif")
    corrupt = tmp_path / "corrupt.tif"
    corrupt.write_bytes(b"invalid raster")
    with pytest.raises(InvalidEOInputError):
        read_metadata(corrupt)
    other = tmp_path / "other.img"
    with rasterio.open(
        other,
        "w",
        driver="HFA",
        width=2,
        height=2,
        count=1,
        dtype="uint8",
        transform=rasterio.transform.from_origin(1, 2, 1, 1),
    ):
        pass
    with pytest.raises(UnsupportedDataFormatError):
        read_metadata(other)


def test_write_validation(raster, tmp_path):
    path, data, metadata = raster
    with pytest.raises(InvalidEOInputError):
        write_geotiff(path, data, metadata)
    for array, meta in [
        (data[:, :2], metadata),
        (data.astype("float32"), metadata),
        (data, replace(metadata, crs=None)),
    ]:
        with pytest.raises(InvalidRasterMetadataError):
            write_geotiff(tmp_path / "bad.tif", array, meta)
    with pytest.raises(GeospatialProcessingError):
        write_geotiff(tmp_path / "absent" / "bad.tif", data, metadata)
    with pytest.raises(InvalidEOInputError):
        write_geotiff(tmp_path / "masked.tif", np.ma.array(data), metadata)


def test_single_band(raster, tmp_path):
    _, data, metadata = raster
    meta = replace(metadata, count=1, band_descriptions=("red",))
    output = tmp_path / "single.tif"
    write_geotiff(output, data[0], meta)
    assert read_metadata(output) == meta


def test_nan_nodata(raster, tmp_path):
    _, data, metadata = raster
    meta = replace(metadata, dtype="float32", nodata=float("nan"))
    output = tmp_path / "nan.tif"
    write_geotiff(output, data.astype("float32"), meta)
    assert np.isnan(read_metadata(output).nodata)
