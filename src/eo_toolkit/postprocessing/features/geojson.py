"""Stream GeoJSON-like features to an RFC 7946 FeatureCollection file.

This exporter is independent of polygonization: any iterable of Feature
mappings with Point, Polygon or MultiPolygon geometries in a stated source CRS
can be written.

Output guarantees:

* UTF-8 JSON, strict (no ``NaN``/``Infinity``), WGS84 longitude, latitude
  (PyProj ``always_xy=True``), no legacy ``crs`` member and no ``bbox``
  (a collection bbox is skipped to avoid misleading wrap-around bounds).
* Polygon rings follow the RFC 7946 right-hand rule (exteriors
  counterclockwise, holes clockwise); feature ``id`` and ``properties`` are kept.
* Features are consumed one at a time and written to a temporary sibling file,
  which replaces the destination only after the whole collection succeeds. An
  existing destination is refused; a failure never leaves a final file.

Polygons that cross the antimeridian after transformation are rejected with an
actionable error instead of being emitted as world-spanning shapes. Rounding
(``precision``) happens only when requested; rings that collapse or become
invalid after rounding are rejected.
"""

import json
import math
import os
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from os import PathLike
from pathlib import Path
from typing import Any

from pyproj import CRS as ProjCRS  # type: ignore[import-not-found,unused-ignore]
from pyproj import Transformer  # type: ignore[import-not-found,unused-ignore]
from shapely.geometry import shape  # type: ignore[import-untyped,import-not-found,unused-ignore]
from shapely.geometry.polygon import (  # type: ignore[import-untyped,import-not-found,unused-ignore]
    orient,
)

from eo_toolkit.exceptions import GeospatialProcessingError, InvalidEOInputError
from eo_toolkit.postprocessing.features._geometry import (
    PolygonRings,
    Position,
    as_geometry_mapping,
    crosses_antimeridian,
    parse_position,
    polygonal_parts,
)
from eo_toolkit.postprocessing.features.area import to_proj_crs

PathInput = str | PathLike[str]
WGS84 = ProjCRS.from_epsg(4326)


@dataclass(frozen=True)
class ExportSummary:
    """Result of :func:`write_feature_collection`."""

    destination: Path
    feature_count: int


def _check_properties(properties: Any) -> dict[str, Any] | None:
    if properties is None:
        return None
    if not isinstance(properties, Mapping) or not all(isinstance(k, str) for k in properties):
        raise InvalidEOInputError("Feature properties must be a mapping with string keys")
    try:
        json.dumps(properties, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise InvalidEOInputError(
            f"Feature properties must be strict JSON (no NaN/Infinity, JSON types only): {exc}"
        ) from exc
    return dict(properties)


def _check_id(feature_id: Any) -> str | int | None:
    if feature_id is None:
        return None
    if isinstance(feature_id, bool) or not isinstance(feature_id, str | int):
        raise InvalidEOInputError(f"Feature id must be a string or integer, got {feature_id!r}")
    return feature_id


class _Converter:
    def __init__(self, source_crs: Any, precision: int | None) -> None:
        if precision is not None and (
            isinstance(precision, bool) or not isinstance(precision, int) or precision < 0
        ):
            raise InvalidEOInputError("precision must be a nonnegative integer or None")
        self.precision = precision
        crs = to_proj_crs(source_crs)
        self.identity = crs.equals(WGS84)
        self.transformer = Transformer.from_crs(crs, WGS84, always_xy=True)

    def positions(self, points: Sequence[Position]) -> list[Position]:
        if self.identity:
            out = list(points)
        else:
            xs, ys = self.transformer.transform([p[0] for p in points], [p[1] for p in points])
            out = list(zip(xs, ys, strict=True))
        for lon, lat in out:
            if not (math.isfinite(lon) and math.isfinite(lat)):
                raise GeospatialProcessingError(
                    "Coordinates could not be transformed to WGS84 (outside the CRS area of use)"
                )
            if abs(lat) > 90 or abs(lon) > 180:
                raise GeospatialProcessingError(
                    "Transformed coordinates fall outside WGS84 longitude/latitude ranges; "
                    "check the source CRS and axis order"
                )
        if self.precision is not None:
            out = [(round(x, self.precision), round(y, self.precision)) for x, y in out]
        return out

    def polygon(self, rings: PolygonRings) -> list[list[list[float]]]:
        converted = [self.positions(ring) for ring in rings]
        for ring in converted:
            if crosses_antimeridian(ring):
                raise GeospatialProcessingError(
                    "A polygon crosses the antimeridian after transformation to WGS84. "
                    "This exporter does not split geometries; split it at 180 degrees "
                    "before exporting."
                )
            if len(set(ring[:-1])) < 3 or ring[0] != ring[-1]:
                raise GeospatialProcessingError(
                    "A polygon ring collapsed after transformation or rounding; "
                    "use a higher precision or remove the feature"
                )
        polygon = shape({"type": "Polygon", "coordinates": converted})
        if polygon.is_empty or not polygon.is_valid:
            raise GeospatialProcessingError(
                "A polygon became invalid after transformation or rounding; "
                "use a higher precision or repair it first"
            )
        oriented = orient(polygon, sign=1.0)
        rings_out = [oriented.exterior, *oriented.interiors]
        return [[[float(x), float(y)] for x, y in ring.coords] for ring in rings_out]

    def geometry(self, geometry: Any) -> dict[str, Any]:
        mapping = as_geometry_mapping(geometry)
        geometry_type = mapping.get("type")
        if geometry_type == "Point":
            (lon, lat) = self.positions([parse_position(mapping.get("coordinates"))])[0]
            return {"type": "Point", "coordinates": [float(lon), float(lat)]}
        polygons = polygonal_parts(mapping)  # validates type, rings and finiteness
        converted = [self.polygon(p) for p in polygons]
        if geometry_type == "Polygon":
            return {"type": "Polygon", "coordinates": converted[0] if converted else []}
        return {"type": "MultiPolygon", "coordinates": converted}


def _feature_json(feature: Any, converter: _Converter) -> str:
    if not isinstance(feature, Mapping) or feature.get("type") != "Feature":
        raise InvalidEOInputError("Each item must be a GeoJSON-like Feature mapping")
    if feature.get("geometry") is None:
        raise InvalidEOInputError("Features need a Point, Polygon or MultiPolygon geometry")
    out: dict[str, Any] = {"type": "Feature"}
    feature_id = _check_id(feature.get("id"))
    if feature_id is not None:
        out["id"] = feature_id
    out["geometry"] = converter.geometry(feature["geometry"])
    out["properties"] = _check_properties(feature.get("properties"))
    return json.dumps(out, ensure_ascii=False, allow_nan=False)


def write_feature_collection(
    features: Iterable[Mapping[str, Any]],
    destination: PathInput,
    *,
    source_crs: Any,
    precision: int | None = None,
) -> ExportSummary:
    """Write features as a UTF-8 RFC 7946 FeatureCollection in WGS84.

    Parameters
    ----------
    features:
        Iterable of GeoJSON-like Features whose coordinates are ``(x, y)`` in
        ``source_crs``. Consumed lazily, one feature at a time.
    destination:
        New file path; must not exist and its directory must exist.
    source_crs:
        CRS of the input coordinates (Rasterio/PyProj CRS, EPSG code, WKT).
    precision:
        Decimal places to round output coordinates to; ``None`` (default)
        writes full precision.

    Raises
    ------
    InvalidEOInputError
        Existing destination, missing directory, malformed features,
        non-JSON properties or invalid ids.
    GeospatialProcessingError
        Transformation failure, antimeridian crossing, or rings that collapse
        or become invalid. No destination file is created on any error.
    """
    path = Path(destination)
    if path.exists():
        raise InvalidEOInputError(f"Output already exists: {path}")
    if not path.parent.is_dir():
        raise InvalidEOInputError(f"Output directory does not exist: {path.parent}")
    converter = _Converter(source_crs, precision)

    handle = tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    )
    temp_path = Path(handle.name)
    count = 0
    try:
        with handle:
            handle.write('{"type": "FeatureCollection", "features": [')
            for feature in features:
                handle.write(("\n" if count == 0 else ",\n") + _feature_json(feature, converter))
                count += 1
            handle.write("\n]}\n")
        _publish(temp_path, path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    return ExportSummary(destination=path, feature_count=count)


def _publish(temp_path: Path, path: Path) -> None:
    """Move the finished temporary file into place without overwriting."""
    try:
        os.link(temp_path, path)
    except FileExistsError as exc:
        raise InvalidEOInputError(f"Output already exists: {path}") from exc
    except OSError:
        # Filesystems without hard links: re-check, then rename into place.
        if path.exists():
            raise InvalidEOInputError(f"Output already exists: {path}") from None
        os.replace(temp_path, path)
        return
    temp_path.unlink(missing_ok=True)
