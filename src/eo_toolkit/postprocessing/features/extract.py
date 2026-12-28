"""End-to-end extraction: categorical raster -> validated polygons -> WGS84 GeoJSON.

Pipeline, one feature at a time:

1. Polygonize (:func:`polygonize_raster` for a path, :func:`polygonize_array`
   for an in-memory array with matching :class:`RasterMetadata`).
2. Validate each geometry; repair invalid ones with Shapely ``make_valid`` and
   keep their polygonal parts. Geometries with no polygonal area left are
   dropped and reported as collapsed.
3. Drop features whose geodesic area is below ``min_area_m2``.
4. Optionally simplify with a tolerance in metres (``simplify_m``), then
   re-validate; collapses are reported.
5. Attach properties (class value, area, optional confidence and acquisition
   metadata) and stream to :func:`write_feature_collection`.

Feature ids from polygonization are preserved through every step.
"""

import math
from collections.abc import Collection, Generator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from pyproj import CRS as ProjCRS  # type: ignore[import-not-found,unused-ignore]
from pyproj import Transformer  # type: ignore[import-not-found,unused-ignore]
from shapely import (  # type: ignore[import-untyped,import-not-found,unused-ignore]
    make_valid,
)
from shapely import (  # type: ignore[import-untyped,import-not-found,unused-ignore]
    transform as transform_coordinates,
)
from shapely.geometry import (  # type: ignore[import-untyped,import-not-found,unused-ignore]
    MultiPolygon,
    Polygon,
    mapping,
    shape,
)

from eo_toolkit.exceptions import InvalidEOInputError, InvalidRasterMetadataError
from eo_toolkit.io import RasterMetadata
from eo_toolkit.postprocessing.features.area import (
    UNIT_FACTORS,
    geometry_area,
    linear_unit_metres,
    to_proj_crs,
)
from eo_toolkit.postprocessing.features.geojson import write_feature_collection
from eo_toolkit.postprocessing.features.polygonize import (
    Connectivity,
    Feature,
    FeatureStream,
    polygonize_array,
    polygonize_raster,
)

PathInput = str | PathLike[str]


@dataclass(frozen=True)
class AcquisitionMetadata:
    """Optional provenance copied into every feature's ``acquisition`` property.

    ``acquired_at`` must be timezone-aware and is written as ISO 8601.
    ``extra`` holds further JSON-compatible fields (strings keys only).
    """

    sensor: str | None = None
    platform: str | None = None
    acquired_at: datetime | None = None
    product_id: str | None = None
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("sensor", "platform", "product_id"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise InvalidEOInputError(f"AcquisitionMetadata.{name} must be a string")
        if self.acquired_at is not None and (
            not isinstance(self.acquired_at, datetime) or self.acquired_at.utcoffset() is None
        ):
            raise InvalidEOInputError("acquired_at must be a timezone-aware datetime")
        if not isinstance(self.extra, Mapping) or not all(isinstance(k, str) for k in self.extra):
            raise InvalidEOInputError("AcquisitionMetadata.extra must have string keys")

    def to_properties(self) -> dict[str, Any]:
        """JSON-compatible mapping of the fields that are set."""
        out: dict[str, Any] = dict(self.extra)
        for name in ("sensor", "platform", "product_id"):
            value = getattr(self, name)
            if value is not None:
                out[name] = value
        if self.acquired_at is not None:
            out["acquired_at"] = self.acquired_at.isoformat()
        return out


@dataclass(frozen=True)
class FeatureSummary:
    """What :func:`extract_features` wrote, and what it dropped or repaired."""

    destination: Path
    source_crs: str
    feature_count: int
    class_counts: Mapping[int, int]
    total_area_m2: float
    filtered_min_area: int
    repaired_ids: tuple[int, ...]
    collapsed_ids: tuple[int, ...]

    def to_dict(self) -> dict[str, Any]:
        """Strict JSON-compatible summary."""
        return {
            "destination": str(self.destination),
            "source_crs": self.source_crs,
            "feature_count": self.feature_count,
            "class_counts": {str(k): v for k, v in sorted(self.class_counts.items())},
            "total_area_m2": self.total_area_m2,
            "filtered_min_area": self.filtered_min_area,
            "repaired_ids": list(self.repaired_ids),
            "collapsed_ids": list(self.collapsed_ids),
        }


@dataclass
class _Tally:
    class_counts: dict[int, int] = field(default_factory=dict)
    total_area_m2: float = 0.0
    filtered_min_area: int = 0
    repaired: list[int] = field(default_factory=list)
    collapsed: list[int] = field(default_factory=list)


def _polygonal(geometry: Any) -> Any:
    """Polygon/MultiPolygon made only of the polygonal parts of a geometry, or None."""
    if isinstance(geometry, Polygon | MultiPolygon):
        return None if geometry.is_empty else geometry
    parts: list[Any] = []
    for part in getattr(geometry, "geoms", []):
        if isinstance(part, Polygon) and not part.is_empty:
            parts.append(part)
        elif isinstance(part, MultiPolygon):
            parts.extend(p for p in part.geoms if not p.is_empty)
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else MultiPolygon(parts)


def _repair(geometry: Any) -> tuple[Any, bool]:
    """Return (valid polygonal geometry or None, whether repair was needed)."""
    if geometry.is_valid:
        return _polygonal(geometry), False
    return _polygonal(make_valid(geometry)), True


def _xy(transformer: Transformer) -> Any:
    """Adapt a PyProj transformer to Shapely's (N, 2) coordinate-array callback."""

    def apply(coords: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        x, y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack([x, y])

    return apply


class _Simplifier:
    """Simplify with a tolerance in metres for projected or geographic CRS."""

    def __init__(self, crs: ProjCRS, tolerance_m: float) -> None:
        self.crs = crs
        self.tolerance_m = tolerance_m
        self.native_tolerance = None if crs.is_geographic else tolerance_m / linear_unit_metres(crs)

    def __call__(self, geometry: Any) -> Any:
        if self.native_tolerance is not None:
            return geometry.simplify(self.native_tolerance, preserve_topology=True)
        # Geographic CRS: simplify in a local azimuthal equidistant projection.
        centre = geometry.representative_point()
        local = ProjCRS.from_proj4(
            f"+proj=aeqd +lat_0={centre.y} +lon_0={centre.x} +units=m +type=crs"
        )
        forward = Transformer.from_crs(self.crs, local, always_xy=True)
        back = Transformer.from_crs(local, self.crs, always_xy=True)
        projected = transform_coordinates(geometry, _xy(forward))
        simplified = projected.simplify(self.tolerance_m, preserve_topology=True)
        return transform_coordinates(simplified, _xy(back))


def _check_confidence(confidence: Any) -> float | dict[int, float] | None:
    def valid(value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise InvalidEOInputError("Confidence values must be numbers in [0, 1]")
        number = float(value)
        if not (math.isfinite(number) and 0.0 <= number <= 1.0):
            raise InvalidEOInputError("Confidence values must be numbers in [0, 1]")
        return number

    if confidence is None:
        return None
    if isinstance(confidence, Mapping):
        return {int(k): valid(v) for k, v in confidence.items()}
    return valid(confidence)


def _processed(
    stream: FeatureStream,
    *,
    crs: ProjCRS,
    min_area_m2: float,
    simplifier: _Simplifier | None,
    confidence: float | dict[int, float] | None,
    acquisition: AcquisitionMetadata | None,
    tally: _Tally,
) -> Generator[Feature, None, None]:
    with stream:
        for feature in stream:
            feature_id = int(feature["id"])
            class_value = int(feature["properties"]["class_value"])
            geometry, repaired = _repair(shape(feature["geometry"]))
            if repaired:
                tally.repaired.append(feature_id)
            if geometry is None:
                tally.collapsed.append(feature_id)
                continue
            if geometry_area(mapping(geometry), crs=crs) < min_area_m2:
                tally.filtered_min_area += 1
                continue
            if simplifier is not None:
                geometry, repaired = _repair(simplifier(geometry))
                if repaired and feature_id not in tally.repaired:
                    tally.repaired.append(feature_id)
                if geometry is None:
                    tally.collapsed.append(feature_id)
                    continue
            geometry_mapping = mapping(geometry)
            area_m2 = geometry_area(geometry_mapping, crs=crs)
            properties: dict[str, Any] = {
                "class_value": class_value,
                "area_m2": area_m2,
                "area_ha": area_m2 / UNIT_FACTORS["ha"],
            }
            if isinstance(confidence, dict):
                if class_value in confidence:
                    properties["confidence"] = confidence[class_value]
            elif confidence is not None:
                properties["confidence"] = confidence
            if acquisition is not None:
                properties["acquisition"] = acquisition.to_properties()
            tally.class_counts[class_value] = tally.class_counts.get(class_value, 0) + 1
            tally.total_area_m2 += area_m2
            yield {
                "type": "Feature",
                "id": feature_id,
                "geometry": geometry_mapping,
                "properties": properties,
            }


def extract_features(
    source: PathInput | npt.NDArray[Any],
    destination: PathInput,
    *,
    foreground_classes: Collection[int],
    connectivity: Connectivity = 4,
    min_area_m2: float = 0.0,
    simplify_m: float | None = None,
    raster_metadata: RasterMetadata | None = None,
    valid_mask: npt.NDArray[np.bool_] | None = None,
    confidence: float | Mapping[int, float] | None = None,
    acquisition: AcquisitionMetadata | None = None,
    precision: int | None = None,
) -> FeatureSummary:
    """Extract class polygons from a categorical raster into a WGS84 GeoJSON file.

    Parameters
    ----------
    source:
        Path to a local categorical GeoTIFF (read lazily), or a single-band
        array together with ``raster_metadata``.
    destination:
        New ``.geojson`` path (refused if it exists).
    foreground_classes, connectivity:
        Passed to polygonization; see :func:`polygonize_raster`.
    min_area_m2:
        Drop features with a smaller geodesic area (default 0: keep all).
    simplify_m:
        Optional simplification tolerance in metres (topology-preserving).
    raster_metadata, valid_mask:
        Grid metadata and optional usable-pixel mask for array input.
    confidence:
        Optional score in [0, 1], or a mapping of class value to score,
        written as a ``confidence`` property.
    acquisition:
        Optional provenance written as an ``acquisition`` property.
    precision:
        Optional coordinate rounding (decimal places) for the output.

    Each output feature keeps its polygonization ``id`` and has properties
    ``class_value``, ``area_m2``, ``area_ha`` and, when given, ``confidence``
    and ``acquisition``. ``area_*`` is geodesic, after any simplification.
    """
    if isinstance(min_area_m2, bool) or not isinstance(min_area_m2, int | float):
        raise InvalidEOInputError("min_area_m2 must be a number")
    if not math.isfinite(min_area_m2) or min_area_m2 < 0:
        raise InvalidEOInputError("min_area_m2 must be finite and nonnegative")
    if simplify_m is not None and (
        isinstance(simplify_m, bool)
        or not isinstance(simplify_m, int | float)
        or not math.isfinite(simplify_m)
        or simplify_m <= 0
    ):
        raise InvalidEOInputError("simplify_m must be a positive number or None")
    if acquisition is not None and not isinstance(acquisition, AcquisitionMetadata):
        raise InvalidEOInputError("acquisition must be an AcquisitionMetadata record")
    checked_confidence = _check_confidence(confidence)
    destination_path = Path(destination)
    if destination_path.exists():
        raise InvalidEOInputError(f"Output already exists: {destination_path}")

    if isinstance(source, np.ndarray):
        if raster_metadata is None:
            raise InvalidRasterMetadataError("Array input needs raster_metadata")
        if raster_metadata.crs is None:
            raise InvalidRasterMetadataError("Feature extraction needs a raster CRS")
        stream = polygonize_array(
            source,
            raster_metadata,
            foreground_classes=foreground_classes,
            connectivity=connectivity,
            valid_mask=valid_mask,
        )
    else:
        if raster_metadata is not None or valid_mask is not None:
            raise InvalidEOInputError("raster_metadata and valid_mask apply to array input only")
        stream = polygonize_raster(
            source, foreground_classes=foreground_classes, connectivity=connectivity
        )
        if stream.crs is None:
            stream.close()
            raise InvalidRasterMetadataError("Feature extraction needs a raster CRS")

    crs = to_proj_crs(stream.crs)
    try:
        simplifier = _Simplifier(crs, float(simplify_m)) if simplify_m is not None else None
    except BaseException:
        stream.close()
        raise
    tally = _Tally()
    features = _processed(
        stream,
        crs=crs,
        min_area_m2=float(min_area_m2),
        simplifier=simplifier,
        confidence=checked_confidence,
        acquisition=acquisition,
        tally=tally,
    )
    try:
        summary = write_feature_collection(
            features, destination_path, source_crs=crs, precision=precision
        )
    finally:
        features.close()
        stream.close()
    return FeatureSummary(
        destination=summary.destination,
        source_crs=crs.to_string(),
        feature_count=summary.feature_count,
        class_counts=dict(sorted(tally.class_counts.items())),
        total_area_m2=tally.total_area_m2,
        filtered_min_area=tally.filtered_min_area,
        repaired_ids=tuple(tally.repaired),
        collapsed_ids=tuple(tally.collapsed),
    )
