import json
from dataclasses import replace

import pytest
from affine import Affine

from eo_toolkit.exceptions import InvalidRasterMetadataError
from eo_toolkit.io import read_metadata


def test_serialization(raster):
    result = read_metadata(raster[0]).to_dict()
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["crs"] == "EPSG:32633"
    assert result["bounds"] == [100, 160, 150, 200]
    assert result["resolution"] == [10, 10]
    assert "data" not in result


@pytest.mark.parametrize(
    "changes",
    [
        {"width": 0},
        {"count": -1},
        {"dtype": "object"},
        {"nodata": 999999},
        {"band_descriptions": ("one",)},
        {"transform": Affine.scale(0)},
        {"crs": "EPSG:4326"},
    ],
)
def test_invalid_metadata(raster, changes):
    with pytest.raises(InvalidRasterMetadataError):
        replace(raster[2], **changes)


def test_nonfinite_serialization(raster):
    result = replace(raster[2], dtype="float32", nodata=float("nan")).to_dict()
    assert json.loads(json.dumps(result, allow_nan=False))["nodata"] == "NaN"


def test_rotated_bounds(raster):
    meta = replace(raster[2], transform=Affine(2, 1, 100, -1, -2, 200))
    corners = [meta.transform * point for point in [(0, 0), (5, 0), (0, 4), (5, 4)]]
    assert meta.bounds == (
        min(p[0] for p in corners),
        min(p[1] for p in corners),
        max(p[0] for p in corners),
        max(p[1] for p in corners),
    )
