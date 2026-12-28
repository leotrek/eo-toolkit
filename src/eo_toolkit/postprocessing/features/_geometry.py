"""Private helpers: structural validation of GeoJSON-like polygonal geometries.

Positions are ``(x, y)`` in the stated CRS using the traditional GIS axis order
(longitude before latitude for geographic CRS), as Rasterio produces them.
"""

import math
import numbers
from collections.abc import Mapping, Sequence
from typing import Any

from eo_toolkit.exceptions import InvalidEOInputError

Position = tuple[float, float]
Ring = list[Position]
PolygonRings = list[Ring]

POLYGONAL_TYPES = frozenset({"Polygon", "MultiPolygon"})


def as_geometry_mapping(geometry: Any) -> Mapping[str, Any]:
    """Return a GeoJSON-like mapping from a mapping or ``__geo_interface__`` object."""
    if isinstance(geometry, Mapping):
        return geometry
    interface = getattr(geometry, "__geo_interface__", None)
    if isinstance(interface, Mapping):
        return interface
    raise InvalidEOInputError("Geometry must be a GeoJSON-like mapping")


def parse_position(value: Any) -> Position:
    """Validate one position and return its finite ``(x, y)`` pair."""
    if (
        not isinstance(value, Sequence)
        or isinstance(value, str)
        or len(value) < 2
        or any(isinstance(v, bool) or not isinstance(v, numbers.Real) for v in value)
    ):
        raise InvalidEOInputError(f"Invalid coordinate position: {value!r}")
    x, y = float(value[0]), float(value[1])
    if not (math.isfinite(x) and math.isfinite(y)):
        raise InvalidEOInputError("Coordinates must be finite numbers")
    return (x, y)


def parse_ring(value: Any) -> Ring:
    """Validate a closed linear ring with at least four positions."""
    if not isinstance(value, Sequence) or isinstance(value, str):
        raise InvalidEOInputError("A polygon ring must be a sequence of positions")
    ring = [parse_position(p) for p in value]
    if len(ring) < 4:
        raise InvalidEOInputError("A polygon ring needs at least four positions")
    if ring[0] != ring[-1]:
        raise InvalidEOInputError("A polygon ring must be closed (first == last position)")
    if len(set(ring[:-1])) < 3:
        raise InvalidEOInputError("A polygon ring needs at least three distinct positions")
    return ring


def parse_polygon(value: Any) -> PolygonRings:
    """Validate Polygon coordinates; an empty sequence is an empty polygon."""
    if not isinstance(value, Sequence) or isinstance(value, str):
        raise InvalidEOInputError("Polygon coordinates must be a sequence of rings")
    return [parse_ring(r) for r in value]


def polygonal_parts(geometry: Any) -> list[PolygonRings]:
    """Return the validated polygons of a Polygon or MultiPolygon (empty list if empty)."""
    mapping = as_geometry_mapping(geometry)
    geometry_type = mapping.get("type")
    if geometry_type not in POLYGONAL_TYPES:
        raise InvalidEOInputError(
            f"Expected a Polygon or MultiPolygon geometry, got {geometry_type!r}"
        )
    coordinates = mapping.get("coordinates")
    if not isinstance(coordinates, Sequence) or isinstance(coordinates, str):
        raise InvalidEOInputError("Geometry coordinates must be a sequence")
    if geometry_type == "Polygon":
        polygon = parse_polygon(coordinates)
        return [polygon] if polygon else []
    polygons = [parse_polygon(p) for p in coordinates]
    return [p for p in polygons if p]


def crosses_antimeridian(ring: Sequence[Position]) -> bool:
    """True when consecutive longitudes jump by more than 180 degrees."""
    return any(abs(b[0] - a[0]) > 180.0 for a, b in zip(ring, ring[1:], strict=False))
