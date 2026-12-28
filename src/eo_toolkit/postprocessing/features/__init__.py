"""Geospatial feature extraction: polygonization, area and RFC 7946 GeoJSON (#19).

Requires the optional dependencies in this directory's ``requirements.txt``
(Shapely and PyProj). Importing ``eo_toolkit`` or other subpackages does not.
"""

from eo_toolkit.postprocessing.features.area import (
    EQUAL_AREA_METHODS,
    UNIT_FACTORS,
    AreaMethod,
    AreaUnit,
    geometry_area,
)
from eo_toolkit.postprocessing.features.extract import (
    AcquisitionMetadata,
    FeatureSummary,
    extract_features,
)
from eo_toolkit.postprocessing.features.geojson import ExportSummary, write_feature_collection
from eo_toolkit.postprocessing.features.polygonize import (
    SUPPORTED_DTYPES,
    Connectivity,
    Feature,
    FeatureStream,
    polygonize_array,
    polygonize_raster,
)

__all__ = [
    "EQUAL_AREA_METHODS",
    "SUPPORTED_DTYPES",
    "UNIT_FACTORS",
    "AcquisitionMetadata",
    "AreaMethod",
    "AreaUnit",
    "Connectivity",
    "ExportSummary",
    "Feature",
    "FeatureStream",
    "FeatureSummary",
    "extract_features",
    "geometry_area",
    "polygonize_array",
    "polygonize_raster",
    "write_feature_collection",
]
