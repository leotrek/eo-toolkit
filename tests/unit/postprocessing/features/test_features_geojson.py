"""RFC 7946 FeatureCollection export (#19)."""

import json
import math

import pytest

pytest.importorskip("shapely")
pytest.importorskip("pyproj")

from shapely.geometry import shape  # noqa: E402

from eo_toolkit.exceptions import GeospatialProcessingError, InvalidEOInputError  # noqa: E402
from eo_toolkit.postprocessing.features import (  # noqa: E402
    ExportSummary,
    write_feature_collection,
)


def strict_load(path):
    def reject(token):
        raise ValueError(f"non-strict JSON constant {token}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)


def square(x0, y0, size, *, clockwise=False):
    ring = [[x0, y0], [x0 + size, y0], [x0 + size, y0 + size], [x0, y0 + size], [x0, y0]]
    return ring[::-1] if clockwise else ring


def feature(geometry, *, fid=1, properties=None):
    return {"type": "Feature", "id": fid, "geometry": geometry, "properties": properties or {}}


def signed_area(ring):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:], strict=False))


def leftover_files(directory):
    return sorted(p.name for p in directory.iterdir())


class TestOutput:
    def test_projected_polygon_with_hole_ids_and_unicode(self, tmp_path):
        outer = square(500_000, 0, 1_000, clockwise=True)  # deliberately clockwise
        hole = square(500_250, 250, 500)  # deliberately counterclockwise
        features = [
            feature(
                {"type": "Polygon", "coordinates": [outer, hole]},
                fid="flood-1",
                properties={"name": "Río Bravo ✓", "confidence": 0.8, "tags": ["a", None]},
            ),
            feature({"type": "Point", "coordinates": [500_000, 0]}, fid=2),
        ]
        summary = write_feature_collection(
            features, tmp_path / "out.geojson", source_crs="EPSG:32633"
        )
        assert summary == ExportSummary(destination=tmp_path / "out.geojson", feature_count=2)
        data = strict_load(tmp_path / "out.geojson")
        assert data["type"] == "FeatureCollection"
        assert "crs" not in data and "bbox" not in data
        polygon, point = data["features"]
        assert polygon["id"] == "flood-1"
        assert polygon["properties"] == {
            "name": "Río Bravo ✓",
            "confidence": 0.8,
            "tags": ["a", None],
        }
        assert "Río Bravo ✓" in (tmp_path / "out.geojson").read_text(encoding="utf-8")
        exterior, interior = polygon["geometry"]["coordinates"]
        assert signed_area(exterior) > 0  # RFC 7946 right-hand rule
        assert signed_area(interior) < 0
        # Control point: UTM 33N (500000, 0) is longitude 15, latitude 0 (lon first).
        assert point["geometry"]["coordinates"] == pytest.approx([15.0, 0.0], abs=1e-9)
        for lon, lat in exterior + interior:
            assert 14.9 < lon < 15.1 and -0.01 < lat < 0.02

    def test_wgs84_axis_order_passthrough_and_web_mercator(self, tmp_path):
        features = [feature({"type": "Point", "coordinates": [-122.3, 47.6]})]
        write_feature_collection(features, tmp_path / "a.geojson", source_crs="EPSG:4326")
        point = strict_load(tmp_path / "a.geojson")["features"][0]["geometry"]
        assert point["coordinates"] == [-122.3, 47.6]  # longitude, latitude
        x = 6_378_137 * math.radians(-122.3)
        y = 6_378_137 * math.log(math.tan(math.pi / 4 + math.radians(47.6) / 2))
        features = [feature({"type": "Point", "coordinates": [x, y]})]
        write_feature_collection(features, tmp_path / "b.geojson", source_crs="EPSG:3857")
        point = strict_load(tmp_path / "b.geojson")["features"][0]["geometry"]
        assert point["coordinates"] == pytest.approx([-122.3, 47.6], abs=1e-9)

    def test_multipolygon_kept(self, tmp_path):
        geometry = {
            "type": "MultiPolygon",
            "coordinates": [[square(10, 10, 1)], [square(20, 20, 1)]],
        }
        write_feature_collection([feature(geometry)], tmp_path / "m.geojson", source_crs=4326)
        out = strict_load(tmp_path / "m.geojson")["features"][0]["geometry"]
        assert out["type"] == "MultiPolygon" and len(out["coordinates"]) == 2
        assert shape(out).area == pytest.approx(2.0)

    def test_empty_collection(self, tmp_path):
        summary = write_feature_collection([], tmp_path / "e.geojson", source_crs="EPSG:4326")
        assert summary.feature_count == 0
        assert strict_load(tmp_path / "e.geojson") == {"type": "FeatureCollection", "features": []}

    def test_precision_rounds_when_requested(self, tmp_path):
        features = [feature({"type": "Point", "coordinates": [1.23456789, 2.98765432]})]
        write_feature_collection(features, tmp_path / "p.geojson", source_crs=4326, precision=3)
        point = strict_load(tmp_path / "p.geojson")["features"][0]["geometry"]
        assert point["coordinates"] == [1.235, 2.988]

    def test_features_consumed_lazily(self, tmp_path):
        consumed = []

        def generate():
            for i in range(3):
                consumed.append(i)
                yield feature({"type": "Point", "coordinates": [i, i]}, fid=i)

        iterator = generate()
        write_feature_collection(iterator, tmp_path / "g.geojson", source_crs=4326)
        assert consumed == [0, 1, 2]


class TestFailures:
    def test_generator_failure_leaves_no_file(self, tmp_path):
        consumed = []

        def broken():
            yield feature({"type": "Point", "coordinates": [0, 0]})
            consumed.append("first written")
            raise RuntimeError("upstream failure")

        with pytest.raises(RuntimeError, match="upstream"):
            write_feature_collection(broken(), tmp_path / "x.geojson", source_crs=4326)
        assert consumed == ["first written"]
        assert leftover_files(tmp_path) == []

    def test_existing_destination_and_missing_directory(self, tmp_path):
        target = tmp_path / "exists.geojson"
        target.write_text("keep me", encoding="utf-8")
        with pytest.raises(InvalidEOInputError, match="already exists"):
            write_feature_collection([], target, source_crs=4326)
        assert target.read_text(encoding="utf-8") == "keep me"
        with pytest.raises(InvalidEOInputError, match="directory"):
            write_feature_collection([], tmp_path / "missing" / "x.geojson", source_crs=4326)

    def test_antimeridian_crossing_rejected(self, tmp_path):
        crossing = {"type": "Polygon", "coordinates": [square(179.5, 0, 1)]}  # reaches 180.5
        with pytest.raises(GeospatialProcessingError):
            write_feature_collection([feature(crossing)], tmp_path / "a.geojson", source_crs=4326)
        # A projected rectangle straddling 180 degrees (PDC Mercator, centred on 150 E).
        projected = {"type": "Polygon", "coordinates": [square(3_200_000, 0, 200_000)]}
        with pytest.raises(GeospatialProcessingError, match="antimeridian"):
            write_feature_collection(
                [feature(projected)], tmp_path / "b.geojson", source_crs="EPSG:3832"
            )
        assert leftover_files(tmp_path) == []

    def test_rounding_collapse_rejected(self, tmp_path):
        tiny = {"type": "Polygon", "coordinates": [square(10.0001, 10.0001, 0.0001)]}
        with pytest.raises(GeospatialProcessingError, match="collapsed"):
            write_feature_collection(
                [feature(tiny)], tmp_path / "t.geojson", source_crs=4326, precision=2
            )
        assert leftover_files(tmp_path) == []

    def test_invalid_polygon_rejected(self, tmp_path):
        bowtie = {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}
        with pytest.raises(GeospatialProcessingError, match="invalid"):
            write_feature_collection([feature(bowtie)], tmp_path / "b.geojson", source_crs=4326)

    @pytest.mark.parametrize(
        ("item", "error", "match"),
        [
            ({"type": "Point"}, InvalidEOInputError, "Feature mapping"),
            ({"type": "Feature", "geometry": None}, InvalidEOInputError, "geometry"),
            (
                feature({"type": "LineString", "coordinates": [[0, 0], [1, 1]]}),
                InvalidEOInputError,
                "Polygon or MultiPolygon",
            ),
            (
                feature({"type": "Point", "coordinates": [0, 0]}, properties={"v": math.nan}),
                InvalidEOInputError,
                "strict JSON",
            ),
            (
                feature({"type": "Point", "coordinates": [0, 0]}, properties={"v": object()}),
                InvalidEOInputError,
                "strict JSON",
            ),
            (
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {1: "x"},
                },
                InvalidEOInputError,
                "string keys",
            ),
            (
                feature({"type": "Point", "coordinates": [0, 0]}, fid=True),
                InvalidEOInputError,
                "id",
            ),
            (
                feature({"type": "Point", "coordinates": [math.inf, 0]}),
                InvalidEOInputError,
                "finite",
            ),
            (
                feature({"type": "Point", "coordinates": [0, 95]}),
                GeospatialProcessingError,
                "ranges",
            ),
        ],
    )
    def test_invalid_features(self, tmp_path, item, error, match):
        with pytest.raises(error, match=match):
            write_feature_collection([item], tmp_path / "bad.geojson", source_crs=4326)
        assert leftover_files(tmp_path) == []

    def test_bad_precision(self, tmp_path):
        with pytest.raises(InvalidEOInputError, match="precision"):
            write_feature_collection([], tmp_path / "x.geojson", source_crs=4326, precision=-1)
