"""Polygonization of categorical GeoTIFFs and arrays (#19)."""

import numpy as np
import pytest

pytest.importorskip("shapely")
pytest.importorskip("pyproj")

import rasterio  # noqa: E402
from _feature_fixtures import GRID, UTM33, categorical, metadata_for  # noqa: E402
from affine import Affine  # noqa: E402
from rasterio.features import rasterize  # noqa: E402
from shapely.geometry import shape  # noqa: E402

from eo_toolkit.exceptions import (  # noqa: E402
    InvalidEOInputError,
    InvalidRasterMetadataError,
    UnsupportedDataFormatError,
)
from eo_toolkit.postprocessing.features import (  # noqa: E402
    FeatureStream,
    polygonize_array,
    polygonize_raster,
)
from eo_toolkit.postprocessing.features import polygonize as polygonize_module  # noqa: E402

ROTATED = Affine(20.0, 5.0, 1_000.0, 5.0, -20.0, 2_000.0)


def _corner(t, col, row):
    return (t.a * col + t.b * row + t.c, t.d * col + t.e * row + t.f)


def _rasterized(features, shape_, transform):
    pairs = [(f["geometry"], f["properties"]["class_value"]) for f in features]
    if not pairs:
        return np.zeros(shape_, dtype="uint8")
    return rasterize(pairs, out_shape=shape_, transform=transform, fill=0, dtype="uint8")


def _expected(array, classes, nodata=255):
    keep = np.isin(array, classes) & (array != nodata)
    return np.where(keep, array, 0).astype("uint8")


class TestPathAPI:
    def test_hole_and_classes(self, write_tif):
        path = write_tif(categorical())
        with polygonize_raster(path, foreground_classes=[1, 2]) as stream:
            assert isinstance(stream, FeatureStream)
            assert stream.crs == UTM33
            assert stream.transform == GRID
            assert stream.foreground_classes == (1, 2)
            features = list(stream)
        assert [f["id"] for f in features] == list(range(1, len(features) + 1))
        by_class = {f["properties"]["class_value"]: f for f in features}
        assert set(by_class) == {1, 2}
        ring = by_class[1]["geometry"]
        assert ring["type"] == "Polygon"
        assert len(ring["coordinates"]) == 2  # exterior + hole
        # Exterior spans pixels 1..5 on a 30 m grid from (500000, 5000000).
        polygon = shape(ring)
        assert polygon.bounds == (500_030.0, 4_999_850.0, 500_150.0, 4_999_970.0)
        assert polygon.area == pytest.approx((16 - 4) * 900)

    def test_round_trip_reproduces_valid_classes(self, write_tif):
        array = categorical()
        path = write_tif(array)
        for connectivity in (4, 8):
            with polygonize_raster(
                path, foreground_classes=[1, 2], connectivity=connectivity
            ) as stream:
                burned = _rasterized(list(stream), array.shape, GRID)
            np.testing.assert_array_equal(burned, _expected(array, [1, 2]))

    def test_rotated_affine_round_trip(self, write_tif):
        array = categorical()
        path = write_tif(array, transform=ROTATED)
        with polygonize_raster(path, foreground_classes=[1, 2, 3]) as stream:
            features = list(stream)
        np.testing.assert_array_equal(
            _rasterized(features, array.shape, ROTATED), _expected(array, [1, 2, 3])
        )
        single = next(f for f in features if f["properties"]["class_value"] == 2)
        corners = {_corner(ROTATED, c, r) for c, r in ((5, 0), (6, 0), (6, 1), (5, 1))}
        assert {tuple(p) for p in single["geometry"]["coordinates"][0]} == corners

    def test_nodata_never_output_and_rejected_as_class(self, write_tif):
        path = write_tif(categorical())
        with polygonize_raster(path, foreground_classes=[0, 1, 2, 3]) as stream:
            values = {f["properties"]["class_value"] for f in stream}
        assert 255 not in values
        with pytest.raises(InvalidEOInputError, match="Nodata"):
            polygonize_raster(path, foreground_classes=[255])

    def test_diagonal_connectivity(self, write_tif):
        array = np.array([[1, 0], [0, 1]], dtype="uint8")
        path = write_tif(array, nodata=None)
        with polygonize_raster(path, foreground_classes=[1], connectivity=4) as stream:
            assert len(list(stream)) == 2
        with polygonize_raster(path, foreground_classes=[1], connectivity=8) as stream:
            assert len(list(stream)) == 1

    def test_does_not_read_full_array(self, write_tif, monkeypatch):
        path = write_tif(categorical())

        def no_read(*args, **kwargs):
            raise AssertionError("polygonize_raster must not read the band into NumPy")

        monkeypatch.setattr(rasterio.io.DatasetReader, "read", no_read)
        with polygonize_raster(path, foreground_classes=[1]) as stream:
            assert len(list(stream)) == 1

    def test_early_close_releases_dataset(self, write_tif, monkeypatch):
        path = write_tif(categorical())
        opened = []
        real_band = polygonize_module.rasterio.band

        def spy_band(dataset, index):
            opened.append(dataset)
            return real_band(dataset, index)

        monkeypatch.setattr(polygonize_module.rasterio, "band", spy_band)
        stream = polygonize_raster(path, foreground_classes=[1, 2])
        next(stream)
        assert not opened[0].closed
        stream.close()
        assert opened[0].closed and stream.closed
        with pytest.raises(StopIteration):
            next(stream)
        stream.close()  # idempotent

    def test_unstarted_stream_close(self, write_tif, monkeypatch):
        path = write_tif(categorical())
        opened = []
        real_band = polygonize_module.rasterio.band
        monkeypatch.setattr(
            polygonize_module.rasterio,
            "band",
            lambda d, i: opened.append(d) or real_band(d, i),
        )
        with polygonize_raster(path, foreground_classes=[1]):
            pass
        assert opened[0].closed

    def test_exhaustion_closes_dataset(self, write_tif, monkeypatch):
        path = write_tif(categorical())
        opened = []
        real_band = polygonize_module.rasterio.band
        monkeypatch.setattr(
            polygonize_module.rasterio,
            "band",
            lambda d, i: opened.append(d) or real_band(d, i),
        )
        stream = polygonize_raster(path, foreground_classes=[1])
        list(stream)
        assert opened[0].closed

    def test_empty_and_all_nodata(self, write_tif):
        zeros = write_tif(np.zeros((3, 3), dtype="uint8"), name="zeros.tif")
        with polygonize_raster(zeros, foreground_classes=[1]) as stream:
            assert list(stream) == []
        nodata = write_tif(np.full((3, 3), 255, dtype="uint8"), name="nodata.tif")
        with polygonize_raster(nodata, foreground_classes=[1]) as stream:
            assert list(stream) == []

    def test_no_crs_is_reported(self, write_tif):
        path = write_tif(categorical(), crs=None)
        with polygonize_raster(path, foreground_classes=[1]) as stream:
            assert stream.crs is None
            assert len(list(stream)) == 1

    def test_errors(self, write_tif, tmp_path):
        path = write_tif(categorical())
        with pytest.raises(InvalidEOInputError, match="does not exist"):
            polygonize_raster(tmp_path / "missing.tif", foreground_classes=[1])
        with pytest.raises(InvalidEOInputError, match="Band"):
            polygonize_raster(path, foreground_classes=[1], band=2)
        with pytest.raises(InvalidEOInputError, match="Connectivity"):
            polygonize_raster(path, foreground_classes=[1], connectivity=6)
        with pytest.raises(InvalidEOInputError, match="at least one"):
            polygonize_raster(path, foreground_classes=[])
        with pytest.raises(InvalidEOInputError, match="outside"):
            polygonize_raster(path, foreground_classes=[300])
        with pytest.raises(InvalidEOInputError, match="integers"):
            polygonize_raster(path, foreground_classes=[1.5])
        with pytest.raises(InvalidEOInputError, match="collection"):
            polygonize_raster(path, foreground_classes="1")

    def test_float_raster_rejected(self, write_tif):
        path = write_tif(np.zeros((3, 3), dtype="float32"), nodata=None)
        with pytest.raises(InvalidEOInputError, match="continuous"):
            polygonize_raster(path, foreground_classes=[1])

    def test_internal_mask_rejected(self, write_tif):
        mask = np.ones((6, 6), dtype=bool)
        mask[0, 0] = False
        path = write_tif(categorical(), nodata=None, internal_mask=mask)
        with pytest.raises(InvalidEOInputError, match="internal mask"):
            polygonize_raster(path, foreground_classes=[1])

    @pytest.mark.filterwarnings("ignore::rasterio.errors.NotGeoreferencedWarning")
    def test_not_a_geotiff(self, tmp_path):
        path = tmp_path / "mask.png"
        with rasterio.open(
            path, "w", driver="PNG", width=2, height=2, count=1, dtype="uint8"
        ) as dataset:
            dataset.write(np.ones((2, 2), dtype="uint8"), 1)
        with pytest.raises(UnsupportedDataFormatError):
            polygonize_raster(path, foreground_classes=[1])


class TestArrayAPI:
    def test_matches_path_api(self, write_tif):
        array = categorical()
        with polygonize_raster(write_tif(array), foreground_classes=[1, 2]) as stream:
            from_path = list(stream)
        from_array = list(polygonize_array(array, metadata_for(array), foreground_classes=[1, 2]))
        assert [shape(f["geometry"]) for f in from_array] == [
            shape(f["geometry"]) for f in from_path
        ]

    def test_band_first_array_and_round_trip(self):
        array = categorical()
        stream = polygonize_array(
            array[np.newaxis], metadata_for(array, transform=ROTATED), foreground_classes=[1, 2, 3]
        )
        assert stream.transform == ROTATED
        burned = _rasterized(list(stream), array.shape, ROTATED)
        np.testing.assert_array_equal(burned, _expected(array, [1, 2, 3]))

    def test_valid_mask_and_masked_array(self):
        array = categorical()
        valid = np.ones_like(array, dtype=bool)
        valid[1, :] = False
        features = list(
            polygonize_array(array, metadata_for(array), foreground_classes=[1], valid_mask=valid)
        )
        burned = _rasterized(features, array.shape, GRID)
        expected = _expected(array, [1])
        expected[1, :] = 0
        np.testing.assert_array_equal(burned, expected)

        masked = np.ma.masked_array(array, mask=~valid)
        features = list(polygonize_array(masked, metadata_for(array), foreground_classes=[1]))
        np.testing.assert_array_equal(_rasterized(features, array.shape, GRID), expected)

    def test_bool_array_converted(self):
        array = np.array([[True, False], [True, True]])
        meta = metadata_for(array, nodata=None, dtype="uint8")
        features = list(polygonize_array(array, meta, foreground_classes=[True]))
        assert len(features) == 1 and features[0]["properties"]["class_value"] == 1
        with pytest.raises(InvalidRasterMetadataError, match="uint8"):
            polygonize_array(
                array, metadata_for(array, nodata=None, dtype="int16"), foreground_classes=[1]
            )

    def test_wide_integer_dtypes(self):
        array = np.zeros((3, 3), dtype="int64")
        array[1, 1] = 2**40
        meta = metadata_for(array, nodata=None)
        features = list(polygonize_array(array, meta, foreground_classes=[2**40]))
        assert features[0]["properties"]["class_value"] == 2**40

    def test_rejections(self):
        array = categorical()
        meta = metadata_for(array)
        with pytest.raises(InvalidEOInputError, match="continuous"):
            polygonize_array(
                array.astype("float32"),
                metadata_for(array, dtype="float32", nodata=None),
                foreground_classes=[1],
            )
        with pytest.raises(InvalidEOInputError, match="Unsupported"):
            big = array.astype("uint64")
            polygonize_array(big, metadata_for(big, nodata=None), foreground_classes=[1])
        with pytest.raises(InvalidRasterMetadataError, match="shape"):
            polygonize_array(array[:3], meta, foreground_classes=[1])
        with pytest.raises(InvalidRasterMetadataError, match="dtype"):
            polygonize_array(array.astype("int16"), meta, foreground_classes=[1])
        with pytest.raises(InvalidEOInputError, match="single-band"):
            polygonize_array(np.stack([array, array]), meta, foreground_classes=[1])
        with pytest.raises(InvalidEOInputError, match="valid_mask"):
            polygonize_array(array, meta, foreground_classes=[1], valid_mask=np.ones((2, 2)))
        with pytest.raises(InvalidEOInputError, match="Nodata"):
            polygonize_array(array, meta, foreground_classes=[255])
        with pytest.raises(InvalidRasterMetadataError, match="RasterMetadata"):
            polygonize_array(array, {"crs": None}, foreground_classes=[1])  # type: ignore[arg-type]
        with pytest.raises(InvalidEOInputError, match="NumPy"):
            polygonize_array(array.tolist(), meta, foreground_classes=[1])  # type: ignore[arg-type]
