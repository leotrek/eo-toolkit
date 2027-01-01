"""Geometry, validity and the portable record."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.windows import Window

from eo_toolkit.exceptions import EOToolkitError, InvalidEOInputError, UnsupportedDataFormatError
from eo_toolkit.io import RasterMetadata, write_geotiff
from eo_toolkit.preprocessing.tiling import (
    RasterTile,
    SourceGrid,
    TileProvenance,
    iter_tiles,
)


def test_rotated_windows_and_band_order(
    scene: Path, cube: np.ndarray, grid: RasterMetadata
) -> None:
    tiles = list(iter_tiles(scene, tile_size=(3, 4), bands=[3, 1]))
    assert [t.window for t in tiles] == [
        Window(0, 0, 4, 3),
        Window(4, 0, 3, 3),
        Window(0, 3, 4, 2),
        Window(4, 3, 3, 2),
    ]
    assert len({t.tile_id for t in tiles}) == 4
    assert [t.tile_id for t in tiles] == [
        t.tile_id for t in iter_tiles(scene, tile_size=(3, 4), bands=[3, 1])
    ]
    assert tiles[-1].metadata.bounds == (400046, 4599964, 400080, 4599983)
    for t in tiles:
        t.validate()
        w = t.window
        assert t.source_grid == SourceGrid.from_metadata(grid)
        assert t.bands == (3, 1)
        assert t.metadata == replace(
            grid,
            count=2,
            width=w.width,
            height=w.height,
            band_descriptions=("infrared", "red"),
            transform=Affine(
                10,
                2,
                400000 + 10 * w.col_off + 2 * w.row_off,
                1,
                -8,
                4600000 + w.col_off - 8 * w.row_off,
            ),
        )
        expected = cube[[2, 0]][(slice(None), *w.toslices())]
        np.testing.assert_array_equal(t.data, expected)
        np.testing.assert_array_equal(t.valid, expected != grid.nodata)
        assert t.provenance == TileProvenance(
            "demo", "2026-03-12T10:00:00Z", (1.0, 0.25), (3, 1), ("m", "m")
        )


@pytest.mark.parametrize(
    ("size", "overlap", "expected"),
    [
        ((3, 4), (1, 1), 4),
        ((4, 3), (2, 1), 6),
        ((1, 1), (0, 0), 35),
        ((5, 7), (0, 0), 1),
        ((9, 10), (8, 9), 1),
        ((4, 2), (3, 1), 12),
    ],
)
def test_stride_stops_at_each_edge(
    scene: Path, size: tuple[int, int], overlap: tuple[int, int], expected: int
) -> None:
    covered = np.zeros((5, 7), dtype=bool)
    windows = []
    for t in iter_tiles(scene, tile_size=size, overlap=overlap):
        w = t.window
        windows.append((w.row_off, w.col_off))
        assert w.height <= size[0] and w.width <= size[1]
        assert w.row_off % (size[0] - overlap[0]) == w.col_off % (size[1] - overlap[1]) == 0
        covered[w.toslices()] = True
    assert len(windows) == expected
    assert windows == sorted(windows)
    assert covered.all()


def test_masks_valid_zero_and_independent_overlapping_payloads(
    tmp_path: Path, cube: np.ndarray, grid: RasterMetadata
) -> None:
    path = tmp_path / "masked.tif"
    write_geotiff(path, cube, grid)
    with rasterio.open(path, "r+") as writer:
        mask = np.ones((5, 7), dtype=bool)
        mask[0, 2] = False
        writer.write_mask(mask)
    left, right = iter_tiles(path, tile_size=(5, 4), overlap=(0, 1))
    assert left.valid[:, 0, 0].all() and left.data[0, 0, 0] == 0
    assert not left.valid[:, 0, 2].any()
    assert not right.valid[2, 3, 2]
    left.data[:, 0, 3] = 100
    left.valid[:, 0, 3] = False
    assert right.valid[:, 0, 0].all()
    np.testing.assert_array_equal(right.data[:, 0, 0], cube[:, 0, 3])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"tile_size": (0, 2)},
        {"tile_size": (2, -1)},
        {"tile_size": (2, 2.0)},
        {"tile_size": (False, 1)},
        {"tile_size": 2},
        {"overlap": (0, 2)},
        {"overlap": (2, 0)},
        {"overlap": (0, -1)},
        {"overlap": (1,)},
        {"overlap": (1.0, 0)},
        {"bands": []},
        {"bands": [0]},
        {"bands": [4]},
        {"bands": [True]},
        {"bands": 2},
    ],
)
def test_invalid_parameters(scene: Path, kwargs: dict) -> None:
    with pytest.raises(InvalidEOInputError):
        next(iter_tiles(scene, **{"tile_size": (2, 2), **kwargs}))


def test_local_gtiff_only(tmp_path: Path) -> None:
    with pytest.raises(InvalidEOInputError) as err:
        next(iter_tiles("https://example.invalid/s.tif?key=private", tile_size=(1, 1)))
    assert "private" not in str(err.value)
    with pytest.raises(InvalidEOInputError):
        next(iter_tiles(tmp_path / "absent.tif", tile_size=(1, 1)))
    path = tmp_path / "other.img"
    with rasterio.open(
        path,
        "w",
        driver="HFA",
        width=1,
        height=1,
        count=1,
        dtype="uint8",
        transform=Affine.translation(1, 2),
    ) as ds:
        ds.write(np.zeros((1, 1, 1), dtype="uint8"))
    with pytest.raises(UnsupportedDataFormatError):
        next(iter_tiles(path, tile_size=(1, 1)))


def test_strict_json_with_nan_and_odd_mask(tmp_path: Path, grid: RasterMetadata) -> None:
    path = tmp_path / "test.tif"
    data = np.array([[[np.nan, 2.25, 0.0]]], dtype="float32")
    write_geotiff(
        path,
        data,
        replace(
            grid,
            width=3,
            height=1,
            count=1,
            dtype="float32",
            nodata=np.nan,
            band_descriptions=("water",),
        ),
    )
    (tile,) = iter_tiles(path, tile_size=(2, 4))
    doc = json.dumps(tile.to_dict(), allow_nan=False)
    assert str(path) not in doc and "NaN" in doc
    cloned = RasterTile.from_dict(json.loads(doc))
    np.testing.assert_array_equal(cloned.data, data)
    np.testing.assert_array_equal(cloned.valid, [[[False, True, True]]])
    assert json.loads(json.dumps(cloned.to_dict(), allow_nan=False)) == json.loads(doc)
    cloned.data[0, 0, 1] = -2
    assert tile.data[0, 0, 1] == 2.25


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("version", 2),
        ("tile_id", ""),
        ("data", "?"),
        ("valid", ""),
        ("source_grid", {}),
        ("window", [1, 0, 2, 2]),
        ("bands", [1, 2]),
    ],
)
def test_bad_serialization(scene: Path, key: str, value: object) -> None:
    record = next(iter_tiles(scene, tile_size=(2, 2))).to_dict()
    assert "private" not in json.dumps(record)
    record[key] = value
    with pytest.raises(EOToolkitError):
        RasterTile.from_dict(record)
