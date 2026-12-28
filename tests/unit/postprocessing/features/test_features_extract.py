"""End-to-end extraction and integration round trips (#19)."""

import json
from datetime import UTC, datetime

import numpy as np
import pytest

pytest.importorskip("shapely")
pytest.importorskip("pyproj")

from _feature_fixtures import GRID, UTM33, categorical, metadata_for  # noqa: E402
from pyproj import Transformer  # noqa: E402
from rasterio.features import rasterize  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from shapely import transform as transform_coordinates  # noqa: E402
from shapely.geometry import mapping, shape  # noqa: E402

from eo_toolkit.exceptions import (  # noqa: E402
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.postprocessing.features import (  # noqa: E402
    AcquisitionMetadata,
    FeatureSummary,
    extract_features,
    geometry_area,
    polygonize_raster,
    write_feature_collection,
)

PIXEL_M2 = 900 / 0.9996**2  # true area of a 30 m UTM pixel near the central meridian


def load(path):
    def reject(token):
        raise ValueError(token)

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)


class TestExtract:
    def test_geotiff_to_geojson(self, write_tif, tmp_path):
        acquisition = AcquisitionMetadata(
            sensor="MSI",
            platform="Sentinel-2A",
            acquired_at=datetime(2026, 8, 1, 18, 30, tzinfo=UTC),
            product_id="S2A_TEST",
            extra={"cloud_cover": 3.5},
        )
        summary = extract_features(
            write_tif(categorical()),
            tmp_path / "out.geojson",
            foreground_classes=[1, 2],
            confidence={1: 0.9},
            acquisition=acquisition,
        )
        assert isinstance(summary, FeatureSummary)
        assert summary.feature_count == 2
        assert summary.class_counts == {1: 1, 2: 1}
        assert summary.source_crs == "EPSG:32633"
        assert summary.repaired_ids == () and summary.collapsed_ids == ()
        assert summary.total_area_m2 == pytest.approx(13 * PIXEL_M2, rel=1e-4)
        json.dumps(summary.to_dict(), allow_nan=False)

        data = load(tmp_path / "out.geojson")
        assert data["type"] == "FeatureCollection" and "crs" not in data
        by_class = {f["properties"]["class_value"]: f for f in data["features"]}
        ring = by_class[1]
        assert ring["id"] in (1, 2)
        assert len(ring["geometry"]["coordinates"]) == 2  # hole survives
        assert ring["properties"]["area_m2"] == pytest.approx(12 * PIXEL_M2, rel=1e-4)
        assert ring["properties"]["area_ha"] == pytest.approx(
            ring["properties"]["area_m2"] / 10_000
        )
        assert ring["properties"]["confidence"] == 0.9
        assert "confidence" not in by_class[2]["properties"]  # no score for class 2
        assert ring["properties"]["acquisition"] == {
            "cloud_cover": 3.5,
            "sensor": "MSI",
            "platform": "Sentinel-2A",
            "product_id": "S2A_TEST",
            "acquired_at": "2026-08-01T18:30:00+00:00",
        }

    def test_ids_match_polygonization(self, write_tif, tmp_path):
        path = write_tif(categorical())
        with polygonize_raster(path, foreground_classes=[1, 2]) as stream:
            expected = {f["id"]: f["properties"]["class_value"] for f in stream}
        extract_features(path, tmp_path / "o.geojson", foreground_classes=[1, 2])
        got = {
            f["id"]: f["properties"]["class_value"]
            for f in load(tmp_path / "o.geojson")["features"]
        }
        assert got == expected

    def test_array_input_with_metadata_and_mask(self, tmp_path):
        array = categorical()
        valid = np.ones_like(array, dtype=bool)
        valid[0, 5] = False  # hide the class-2 pixel
        summary = extract_features(
            array,
            tmp_path / "a.geojson",
            foreground_classes=[1, 2],
            raster_metadata=metadata_for(array),
            valid_mask=valid,
            confidence=0.5,
        )
        assert summary.class_counts == {1: 1}
        feature = load(tmp_path / "a.geojson")["features"][0]
        assert feature["properties"]["confidence"] == 0.5

    def test_min_area_filter(self, write_tif, tmp_path):
        summary = extract_features(
            write_tif(categorical()),
            tmp_path / "m.geojson",
            foreground_classes=[1, 2],
            min_area_m2=2 * PIXEL_M2,
        )
        assert summary.class_counts == {1: 1}
        assert summary.filtered_min_area == 1

    def test_diagonal_region_is_repaired_and_reported(self, write_tif, tmp_path):
        array = np.array([[1, 0], [0, 1]], dtype="uint8")
        summary = extract_features(
            write_tif(array, nodata=None),
            tmp_path / "d.geojson",
            foreground_classes=[1],
            connectivity=8,
        )
        assert summary.repaired_ids == (1,)
        feature = load(tmp_path / "d.geojson")["features"][0]
        assert feature["id"] == 1
        assert feature["geometry"]["type"] == "MultiPolygon"
        assert shape(feature["geometry"]).is_valid

    def test_simplification_in_metres(self, write_tif, tmp_path):
        staircase = np.zeros((20, 20), dtype="uint8")
        for row in range(20):
            staircase[row, : row + 1] = 1
        path = write_tif(staircase, nodata=None)
        extract_features(path, tmp_path / "raw.geojson", foreground_classes=[1])
        extract_features(path, tmp_path / "s.geojson", foreground_classes=[1], simplify_m=45)
        raw = load(tmp_path / "raw.geojson")["features"][0]["geometry"]["coordinates"][0]
        simple = load(tmp_path / "s.geojson")["features"][0]["geometry"]["coordinates"][0]
        assert len(simple) < len(raw)

    def test_simplification_geographic_crs(self, write_tif, tmp_path):
        staircase = np.zeros((10, 10), dtype="uint8")
        for row in range(10):
            staircase[row, : row + 1] = 1
        path = write_tif(
            staircase, crs="EPSG:4326", transform=from_origin(10, 50, 0.001, 0.001), nodata=None
        )
        extract_features(path, tmp_path / "raw.geojson", foreground_classes=[1])
        extract_features(path, tmp_path / "s.geojson", foreground_classes=[1], simplify_m=200)
        raw = load(tmp_path / "raw.geojson")["features"][0]["geometry"]["coordinates"][0]
        simple = load(tmp_path / "s.geojson")["features"][0]["geometry"]["coordinates"][0]
        assert len(simple) < len(raw)

    def test_empty_mask_gives_empty_collection(self, write_tif, tmp_path):
        summary = extract_features(
            write_tif(np.zeros((3, 3), dtype="uint8")),
            tmp_path / "e.geojson",
            foreground_classes=[1],
        )
        assert summary.feature_count == 0
        assert load(tmp_path / "e.geojson") == {"type": "FeatureCollection", "features": []}

    def test_rejections(self, write_tif, tmp_path):
        array = categorical()
        path = write_tif(array)
        with pytest.raises(InvalidRasterMetadataError, match="CRS"):
            extract_features(
                write_tif(array, name="nocrs.tif", crs=None),
                tmp_path / "x.geojson",
                foreground_classes=[1],
            )
        with pytest.raises(InvalidRasterMetadataError, match="raster_metadata"):
            extract_features(array, tmp_path / "x.geojson", foreground_classes=[1])
        with pytest.raises(InvalidEOInputError, match="array input only"):
            extract_features(
                path,
                tmp_path / "x.geojson",
                foreground_classes=[1],
                raster_metadata=metadata_for(array),
            )
        with pytest.raises(InvalidEOInputError, match="min_area_m2"):
            extract_features(path, tmp_path / "x.geojson", foreground_classes=[1], min_area_m2=-1)
        with pytest.raises(InvalidEOInputError, match="simplify_m"):
            extract_features(path, tmp_path / "x.geojson", foreground_classes=[1], simplify_m=0)
        with pytest.raises(InvalidEOInputError, match="Confidence"):
            extract_features(path, tmp_path / "x.geojson", foreground_classes=[1], confidence=1.5)
        with pytest.raises(InvalidEOInputError, match="acquisition"):
            extract_features(
                path, tmp_path / "x.geojson", foreground_classes=[1], acquisition={"a": 1}
            )
        (tmp_path / "taken.geojson").write_text("{}", encoding="utf-8")
        with pytest.raises(InvalidEOInputError, match="already exists"):
            extract_features(path, tmp_path / "taken.geojson", foreground_classes=[1])

    def test_acquisition_record_validation(self):
        with pytest.raises(InvalidEOInputError, match="timezone"):
            AcquisitionMetadata(acquired_at=datetime(2026, 1, 1))
        with pytest.raises(InvalidEOInputError, match="string"):
            AcquisitionMetadata(sensor=5)  # type: ignore[arg-type]

    def test_failed_export_leaves_no_file(self, write_tif, tmp_path):
        # A raster straddling 180 degrees: the exporter refuses the crossing polygon.
        array = np.ones((2, 4), dtype="uint8")
        path = write_tif(
            array, crs="EPSG:3832", transform=from_origin(3_200_000, 100_000, 50_000, 50_000)
        )
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        with pytest.raises(GeospatialProcessingError, match="antimeridian"):
            extract_features(path, out_dir / "x.geojson", foreground_classes=[1])
        assert list(out_dir.iterdir()) == []


class TestIntegration:
    def test_geotiff_polygon_round_trips_through_export(self, write_tif, tmp_path):
        """Polygonize -> export to WGS84 -> transform back -> rasterize == source classes."""
        array = categorical()
        path = write_tif(array)
        with polygonize_raster(path, foreground_classes=[1, 2]) as stream:
            write_feature_collection(stream, tmp_path / "rt.geojson", source_crs=stream.crs)
        back = Transformer.from_crs("EPSG:4326", UTM33.to_wkt(), always_xy=True)

        def to_utm(coords):
            x, y = back.transform(coords[:, 0], coords[:, 1])
            return np.column_stack([x, y])

        shapes_back = [
            (
                mapping(transform_coordinates(shape(f["geometry"]), to_utm)),
                f["properties"]["class_value"],
            )
            for f in load(tmp_path / "rt.geojson")["features"]
        ]
        burned = rasterize(
            shapes_back, out_shape=array.shape, transform=GRID, fill=0, dtype="uint8"
        )
        expected = np.where(np.isin(array, [1, 2]), array, 0)
        np.testing.assert_array_equal(burned, expected)
        areas = [geometry_area(g, crs=UTM33) for g, _ in shapes_back]
        assert sum(areas) == pytest.approx(13 * PIXEL_M2, rel=1e-4)

    def test_stream_consumed_lazily_by_export(self, write_tif, tmp_path):
        path = write_tif(categorical())
        seen = []
        with polygonize_raster(path, foreground_classes=[1, 2]) as stream:

            def tracked():
                for item in stream:
                    seen.append(item["id"])
                    yield item
                    if len(seen) == 1:
                        raise RuntimeError("stop after first feature")

            with pytest.raises(RuntimeError):
                write_feature_collection(tracked(), tmp_path / "l.geojson", source_crs=stream.crs)
        assert seen == [1]
        assert not (tmp_path / "l.geojson").exists()
