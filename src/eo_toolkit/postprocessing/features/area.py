"""Physically meaningful polygon areas for geographic and projected CRS.

Two methods are offered:

``"geodesic"`` (default)
    Coordinates are transformed to the CRS's own geodetic (longitude, latitude)
    system with an explicit ``always_xy`` axis order, and each ring's area is
    computed on that CRS's ellipsoid with :class:`pyproj.Geod` (Karney's
    algorithm). Each edge is interpreted as a *geodesic* between its vertices.
    Straight edges of projected inputs are densified before transformation (no
    vertex more than ``DENSIFY_METRES`` apart, measured in the projected CRS) so
    that the geodesic edges follow the projected straight lines closely.

``"planar"``
    The shoelace area in the CRS itself, permitted only for documented
    equal-area projections (see ``EQUAL_AREA_METHODS``). The CRS linear unit is
    converted to metres. Geographic (degree) CRS, unknown CRS and projections
    that do not preserve area are rejected, because planar area there is not a
    physical area.

Holes are subtracted using absolute ring areas, so the result does not depend
on ring orientation. Empty geometries have area 0.

Limitations (rejected with :class:`GeospatialProcessingError`, geodesic mode):
rings that cross the antimeridian (a longitude jump over 180 degrees), rings
that encircle a pole, and parts larger than half the ellipsoid, whose intended
side is ambiguous. Split such geometries before measuring.
"""

import math
from collections.abc import Sequence
from typing import Any, Literal

from pyproj import CRS as ProjCRS  # type: ignore[import-not-found,unused-ignore]
from pyproj import Geod, Transformer  # type: ignore[import-not-found,unused-ignore]
from pyproj.exceptions import CRSError  # type: ignore[import-not-found,unused-ignore]

from eo_toolkit.exceptions import (
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.postprocessing.features._geometry import (
    PolygonRings,
    Position,
    Ring,
    crosses_antimeridian,
    polygonal_parts,
)

AreaUnit = Literal["m2", "ha", "km2"]
AreaMethod = Literal["geodesic", "planar"]

#: Square metres per unit: 1 ha = 10,000 m², 1 km² = 1,000,000 m².
UNIT_FACTORS: dict[str, float] = {"m2": 1.0, "ha": 10_000.0, "km2": 1_000_000.0}

#: PROJ projection method names accepted by ``method="planar"``.
EQUAL_AREA_METHODS = frozenset(
    {
        "Albers Equal Area",
        "Lambert Azimuthal Equal Area",
        "Lambert Azimuthal Equal Area (Spherical)",
        "Lambert Cylindrical Equal Area",
        "Lambert Cylindrical Equal Area (Spherical)",
        "Equal Earth",
        "Mollweide",
        "Sinusoidal",
        "Interrupted Goode Homolosine",
    }
)

#: Maximum edge length (metres, measured in the projected CRS) before densifying.
DENSIFY_METRES = 1_000.0


def to_proj_crs(crs: Any) -> ProjCRS:
    """Convert a Rasterio/PyProj CRS, EPSG code or WKT/PROJ string to a PyProj CRS."""
    if crs is None:
        raise InvalidRasterMetadataError("An explicit CRS is required")
    try:
        if hasattr(crs, "to_wkt"):
            return ProjCRS.from_wkt(crs.to_wkt())
        return ProjCRS.from_user_input(crs)
    except CRSError as exc:
        raise InvalidRasterMetadataError(f"Unrecognized CRS {crs!r}: {exc}") from exc


def linear_unit_metres(crs: ProjCRS) -> float:
    """SI units per CRS unit of the first axis (metres, or radians for degrees)."""
    axes = crs.axis_info
    if not axes or axes[0].unit_conversion_factor in (None, 0):
        raise InvalidRasterMetadataError(f"CRS has no usable linear unit: {crs.name}")
    factor = float(axes[0].unit_conversion_factor)
    if not math.isfinite(factor) or factor <= 0:
        raise InvalidRasterMetadataError(f"CRS has no usable linear unit: {crs.name}")
    return factor


def _shoelace(ring: Sequence[Position]) -> float:
    return 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:], strict=False)))


def _densify(ring: Ring, max_segment: float) -> Ring:
    out: Ring = [ring[0]]
    for a, b in zip(ring, ring[1:], strict=False):
        steps = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / max_segment))
        for i in range(1, steps + 1):
            t = i / steps
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def _encircles_pole(ring: Sequence[Position]) -> bool:
    total = 0.0
    for a, b in zip(ring, ring[1:], strict=False):
        delta = b[0] - a[0]
        if delta > 180:
            delta -= 360
        elif delta < -180:
            delta += 360
        total += delta
    return abs(total) > 180.0


def _ellipsoid_surface(a: float, es: float) -> float:
    """Total surface area of an ellipsoid of revolution (es = eccentricity squared)."""
    if es <= 0:
        return 4 * math.pi * a * a
    e = math.sqrt(es)
    return 2 * math.pi * a * a * (1 + (1 - es) / e * math.atanh(e))


def _geodesic_area(polygons: list[PolygonRings], crs: ProjCRS) -> float:
    geod_crs = crs.geodetic_crs
    if geod_crs is None:
        raise InvalidRasterMetadataError(f"CRS has no geodetic datum: {crs.name}")
    ellipsoid = geod_crs.ellipsoid
    if ellipsoid is None:
        raise InvalidRasterMetadataError(f"CRS has no ellipsoid: {crs.name}")
    geod = Geod(a=ellipsoid.semi_major_metre, rf=ellipsoid.inverse_flattening or 0.0)
    max_area = 0.5 * _ellipsoid_surface(geod.a, geod.es)
    transformer: Transformer | None = None
    densify_step = 0.0
    if crs.is_geographic:
        factor = linear_unit_metres(crs)
        if not math.isclose(factor, math.pi / 180, rel_tol=1e-9):
            raise InvalidRasterMetadataError(
                f"Geographic CRS must use degrees, got {crs.axis_info[0].unit_name}"
            )
    else:
        transformer = Transformer.from_crs(crs, geod_crs, always_xy=True)
        densify_step = DENSIFY_METRES / linear_unit_metres(crs)

    total = 0.0
    for polygon in polygons:
        part = 0.0
        for index, ring in enumerate(polygon):
            if transformer is not None:
                dense = _densify(ring, densify_step)
                lons, lats = transformer.transform([p[0] for p in dense], [p[1] for p in dense])
                points = list(zip(lons, lats, strict=True))
            else:
                points = list(ring)
            if not all(math.isfinite(x) and math.isfinite(y) for x, y in points):
                raise GeospatialProcessingError("Coordinates fall outside the CRS area of use")
            if any(abs(y) > 90 for _, y in points):
                raise InvalidEOInputError("Latitude outside -90..90; check the CRS and axis order")
            if _encircles_pole(points):
                raise GeospatialProcessingError(
                    "Geometry encircles a pole; split it into smaller parts first"
                )
            if crosses_antimeridian(points):
                raise GeospatialProcessingError(
                    "Geometry crosses the antimeridian; split it at 180 degrees first"
                )
            area = abs(
                geod.polygon_area_perimeter([p[0] for p in points], [p[1] for p in points])[0]
            )
            if area > max_area:
                raise GeospatialProcessingError(
                    "Polygon part exceeds half the ellipsoid; its intended side is ambiguous"
                )
            part += area if index == 0 else -area
        if part < -1e-6 * max(1.0, abs(part)):
            raise InvalidEOInputError("Polygon holes are larger than their exterior ring")
        total += max(part, 0.0)
    return total


def _planar_area(polygons: list[PolygonRings], crs: ProjCRS) -> float:
    if not crs.is_projected:
        raise GeospatialProcessingError(
            f"Planar area needs a projected equal-area CRS; {crs.name} is not projected "
            "(degree-based areas are not physical areas). Use method='geodesic'."
        )
    operation = crs.coordinate_operation
    method = operation.method_name if operation is not None else None
    if method not in EQUAL_AREA_METHODS:
        raise GeospatialProcessingError(
            f"Planar area requires an equal-area projection; {crs.name} uses "
            f"{method!r}. Use method='geodesic' or reproject to an equal-area CRS."
        )
    factor = linear_unit_metres(crs)
    total = 0.0
    for polygon in polygons:
        part = _shoelace(polygon[0]) - sum(_shoelace(r) for r in polygon[1:])
        if part < -1e-9 * max(1.0, _shoelace(polygon[0])):
            raise InvalidEOInputError("Polygon holes are larger than their exterior ring")
        total += max(part, 0.0)
    return total * factor * factor


def geometry_area(
    geometry: Any,
    *,
    crs: Any,
    unit: AreaUnit = "m2",
    method: AreaMethod = "geodesic",
) -> float:
    """Area of a GeoJSON-like Polygon or MultiPolygon in an explicit CRS.

    Parameters
    ----------
    geometry:
        GeoJSON-like mapping (or object with ``__geo_interface__``) whose
        coordinates are ``(x, y)`` in ``crs`` — longitude, latitude for
        geographic CRS — not necessarily RFC 7946 WGS84.
    crs:
        Rasterio or PyProj CRS, EPSG code or WKT/PROJ string. Required.
    unit:
        ``"m2"`` (default), ``"ha"`` or ``"km2"``.
    method:
        ``"geodesic"`` (default, any CRS with a datum) or ``"planar"``
        (equal-area projections only).

    Returns
    -------
    float
        Finite, nonnegative area; 0.0 for an empty geometry.
    """
    if unit not in UNIT_FACTORS:
        raise InvalidEOInputError(f"unit must be one of {sorted(UNIT_FACTORS)}")
    if method not in ("geodesic", "planar"):
        raise InvalidEOInputError("method must be 'geodesic' or 'planar'")
    polygons = polygonal_parts(geometry)
    proj_crs = to_proj_crs(crs)
    if not polygons:
        return 0.0
    if method == "geodesic":
        if not (proj_crs.is_geographic or proj_crs.is_projected):
            raise InvalidRasterMetadataError(
                f"Geodesic area needs a geographic or projected CRS, got {proj_crs.name}"
            )
        square_metres = _geodesic_area(polygons, proj_crs)
    else:
        square_metres = _planar_area(polygons, proj_crs)
    if not math.isfinite(square_metres) or square_metres < 0:
        raise GeospatialProcessingError("Area calculation did not produce a finite value")
    return square_metres / UNIT_FACTORS[unit]
