"""Geodesic and planar polygon areas (#19). Expected values are hand-computed
or cross-checked against an independent pyproj.Geod calculation."""

import math

import pytest

pytest.importorskip("shapely")
pytest.importorskip("pyproj")

from pyproj import Geod  # noqa: E402
from rasterio.crs import CRS  # noqa: E402

from eo_toolkit.exceptions import (  # noqa: E402
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.postprocessing.features import geometry_area  # noqa: E402

ALBERS = "EPSG:5070"  # NAD83 / Conus Albers (equal-area, metres)
EASE = "EPSG:6933"  # WGS 84 / EASE-Grid 2.0 Global (cylindrical equal-area)
ALBERS_FT = (
    "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=23 +lon_0=-96 +datum=NAD83 +units=us-ft +type=crs"
)
US_FOOT = 1200 / 3937  # metres, exact by definition


def rect(x0, y0, w, h, *, clockwise=False):
    ring = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h), (x0, y0)]
    return ring[::-1] if clockwise else ring


def polygon(*rings):
    return {"type": "Polygon", "coordinates": [list(r) for r in rings]}


class TestUnitsAndHoles:
    def test_planar_equal_area_rectangle_is_exact(self):
        geometry = polygon(rect(0, 1_000_000, 1_000, 2_000))
        assert geometry_area(geometry, crs=ALBERS, method="planar") == pytest.approx(2_000_000)
        assert geometry_area(geometry, crs=ALBERS, method="planar", unit="ha") == pytest.approx(200)
        assert geometry_area(geometry, crs=ALBERS, method="planar", unit="km2") == pytest.approx(2)

    def test_non_metre_units_are_converted(self):
        geometry = polygon(rect(0, 1_000_000, 1_000, 1_000))  # 1,000 x 1,000 US survey feet
        expected = 1_000_000 * US_FOOT**2  # 92,903.4116... m²
        assert geometry_area(geometry, crs=ALBERS_FT, method="planar") == pytest.approx(
            expected, rel=1e-12
        )
        assert geometry_area(geometry, crs=ALBERS_FT) == pytest.approx(expected, rel=1e-4)

    def test_holes_subtract_regardless_of_ring_order(self):
        outer, hole = rect(0, 1_000_000, 100, 100), rect(25, 1_000_025, 50, 50)
        expected = 100 * 100 - 50 * 50
        for o_cw in (False, True):
            for h_cw in (False, True):
                rings = (
                    rect(0, 1_000_000, 100, 100, clockwise=o_cw),
                    rect(25, 1_000_025, 50, 50, clockwise=h_cw),
                )
                assert geometry_area(polygon(*rings), crs=ALBERS, method="planar") == (
                    pytest.approx(expected)
                )
                assert geometry_area(polygon(*rings), crs=ALBERS) == pytest.approx(
                    expected, rel=1e-6
                )
        assert outer and hole

    def test_multipolygon_parts_sum(self):
        geometry = {
            "type": "MultiPolygon",
            "coordinates": [[rect(0, 1e6, 10, 10)], [rect(100, 1e6, 20, 5)]],
        }
        assert geometry_area(geometry, crs=EASE, method="planar") == pytest.approx(200)

    def test_empty_geometry_is_zero(self):
        assert geometry_area({"type": "Polygon", "coordinates": []}, crs=ALBERS) == 0.0
        assert geometry_area({"type": "MultiPolygon", "coordinates": []}, crs="EPSG:4326") == 0.0

    def test_geo_interface_objects(self):
        shapely_geometry = pytest.importorskip("shapely.geometry")
        geometry = shapely_geometry.box(0, 1e6, 10, 1e6 + 10)
        assert geometry_area(geometry, crs=ALBERS, method="planar") == pytest.approx(100)


class TestGeodesic:
    def test_one_degree_cell_matches_independent_geod(self):
        geometry = polygon(rect(0, 0, 1, 1))
        reference = abs(Geod(ellps="WGS84").polygon_area_perimeter([0, 1, 1, 0], [0, 0, 1, 1])[0])
        assert reference == pytest.approx(12_308_778_361.47, rel=1e-9)
        assert geometry_area(geometry, crs="EPSG:4326") == pytest.approx(reference, rel=1e-12)
        assert geometry_area(geometry, crs=CRS.from_epsg(4326), unit="km2") == pytest.approx(
            reference / 1e6, rel=1e-12
        )

    def test_projected_equal_area_agrees_with_planar(self):
        geometry = polygon(rect(-500_000, 1_500_000, 3_000, 2_000))
        planar = geometry_area(geometry, crs=ALBERS, method="planar")
        assert geometry_area(geometry, crs=ALBERS) == pytest.approx(planar, rel=1e-6)

    def test_utm_pixel_area(self):
        # A 30 m UTM pixel near the central meridian; scale factor 0.9996 shrinks
        # grid distances, so the true area is about 900 / 0.9996**2 m².
        geometry = polygon(rect(500_000, 5_000_000, 30, 30))
        assert geometry_area(geometry, crs="EPSG:32633") == pytest.approx(900 / 0.9996**2, rel=1e-4)

    def test_antimeridian_rejected(self):
        geometry = polygon([(179, 0), (-179, 0), (-179, 1), (179, 1), (179, 0)])
        with pytest.raises(GeospatialProcessingError, match="antimeridian"):
            geometry_area(geometry, crs="EPSG:4326")

    def test_pole_rejected(self):
        ring = [(lon, 80.0) for lon in range(-180, 180, 30)]
        ring.append(ring[0])
        with pytest.raises(GeospatialProcessingError, match="pole"):
            geometry_area(polygon(ring), crs="EPSG:4326")
        # The same situation from a polar stereographic square around the North Pole.
        square = polygon(rect(-100_000, -100_000, 200_000, 200_000))
        with pytest.raises(GeospatialProcessingError, match="pole"):
            geometry_area(square, crs="EPSG:3413")

    def test_hole_larger_than_exterior_rejected(self):
        with pytest.raises(InvalidEOInputError, match="holes"):
            geometry_area(polygon(rect(0, 0, 1, 1), rect(-1, -1, 3, 3)), crs="EPSG:4326")


class TestRejections:
    def test_planar_rejects_geographic_and_non_equal_area(self):
        with pytest.raises(GeospatialProcessingError, match="not projected"):
            geometry_area(polygon(rect(0, 0, 1, 1)), crs="EPSG:4326", method="planar")
        with pytest.raises(GeospatialProcessingError, match="equal-area"):
            geometry_area(polygon(rect(500_000, 0, 30, 30)), crs="EPSG:32633", method="planar")
        with pytest.raises(GeospatialProcessingError, match="equal-area"):
            geometry_area(polygon(rect(0, 0, 30, 30)), crs="EPSG:2927", method="planar")

    def test_crs_required_and_recognized(self):
        with pytest.raises(InvalidRasterMetadataError, match="explicit CRS"):
            geometry_area(polygon(rect(0, 0, 1, 1)), crs=None)
        with pytest.raises(InvalidRasterMetadataError, match="Unrecognized"):
            geometry_area(polygon(rect(0, 0, 1, 1)), crs="not-a-crs")

    @pytest.mark.parametrize(
        ("geometry", "match"),
        [
            ({"type": "LineString", "coordinates": [[0, 0], [1, 1]]}, "Polygon or MultiPolygon"),
            ({"type": "Point", "coordinates": [0, 0]}, "Polygon or MultiPolygon"),
            (polygon([(0, 0), (1, 0), (1, 1), (0, 0.5)]), "closed"),
            (polygon([(0, 0), (1, 0), (0, 0)]), "four positions"),
            (polygon([(0, 0), (1, 0), (math.nan, 1), (0, 0)]), "finite"),
            (polygon([(0, 0), ("a", 0), (1, 1), (0, 0)]), "position"),
            ({"type": "Polygon"}, "sequence"),
            ("POLYGON", "mapping"),
        ],
    )
    def test_invalid_geometries(self, geometry, match):
        with pytest.raises(InvalidEOInputError, match=match):
            geometry_area(geometry, crs="EPSG:4326")

    def test_bad_unit_and_method(self):
        with pytest.raises(InvalidEOInputError, match="unit"):
            geometry_area(polygon(rect(0, 0, 1, 1)), crs="EPSG:4326", unit="acres")  # type: ignore[arg-type]
        with pytest.raises(InvalidEOInputError, match="method"):
            geometry_area(polygon(rect(0, 0, 1, 1)), crs="EPSG:4326", method="fast")  # type: ignore[arg-type]

    def test_latitude_out_of_range(self):
        with pytest.raises(InvalidEOInputError, match="Latitude"):
            geometry_area(polygon([(0, 89), (1, 89), (1, 91), (0, 91), (0, 89)]), crs="EPSG:4326")
