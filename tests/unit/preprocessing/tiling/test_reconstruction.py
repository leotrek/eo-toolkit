"""Lossless round trips, derived products and per-band coverage."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.crs import CRS
from rasterio.windows import Window

from eo_toolkit.exceptions import (
    EOToolkitError,
    GeospatialProcessingError,
    InvalidEOInputError,
    InvalidRasterMetadataError,
)
from eo_toolkit.io import RasterMetadata, read_geotiff, write_geotiff
from eo_toolkit.preprocessing.tiling import (
    RasterTile,
    ReconstructionResult,
    SourceGrid,
    iter_tiles,
    reconstruct_tiles,
)


@pytest.mark.parametrize("compressed", [True, False])
def test_lossless_round_trip(
    scene: Path, cube: np.ndarray, grid: RasterMetadata, tmp_path: Path, compressed: bool
) -> None:
    if not compressed:
        scene = tmp_path / "plain.tif"
        write_geotiff(scene, cube, grid)
    out = tmp_path / "result.tif"
    source_bytes = scene.read_bytes()
    result = reconstruct_tiles(iter_tiles(scene, tile_size=(2, 4)), out, target=grid)
    assert result == ReconstructionResult(grid, (0, 0, 0), (0, 0, 1))
    data, metadata = read_geotiff(out)
    assert metadata == grid
    np.testing.assert_array_equal(data, cube)
    assert scene.read_bytes() == source_bytes
    assert not list(tmp_path.glob(".tiling-*"))


def test_reordered_shuffled_overlapping_serialized_tiles(
    scene: Path, grid: RasterMetadata, cube: np.ndarray, tmp_path: Path
) -> None:
    target = replace(grid, count=2, band_descriptions=("infrared", "red"))
    tiles = list(iter_tiles(scene, tile_size=(3, 4), overlap=(1, 2), bands=(3, 1)))
    records = (json.loads(json.dumps(t.to_dict(), allow_nan=False)) for t in reversed(tiles))
    out = tmp_path / "reordered.tif"
    result = reconstruct_tiles(
        map(RasterTile.from_dict, records), out, target=target, aggregation="last"
    )
    assert result == ReconstructionResult(target, (0, 0), (1, 0))
    data, metadata = read_geotiff(out)
    assert metadata == target
    np.testing.assert_array_equal(data, cube[[2, 0]])
    with rasterio.open(out) as ds:
        assert ds.scales == (1, 0.25)
        assert ds.offsets == (3, 1)
        assert ds.units == ("m", "m")
        assert ds.tags()["SENSOR_ID"] == "demo"
        assert ds.tags()["ACQUISITION_TIME"] == "2026-03-12T10:00:00Z"
        assert "COMMENT" not in ds.tags()


def test_single_pixel_no_nodata(tmp_path: Path, grid: RasterMetadata) -> None:
    one = replace(grid, width=1, height=1, count=1, nodata=None, band_descriptions=("class",))
    path = tmp_path / "one.tif"
    out = tmp_path / "out.tif"
    expected = np.zeros((1, 1, 1), dtype=one.dtype)
    write_geotiff(path, expected, one)
    result = reconstruct_tiles(
        iter_tiles(path, tile_size=(256, 256)), out, target=one, categorical=True
    )
    data, metadata = read_geotiff(out)
    np.testing.assert_array_equal(data, expected)
    assert result == ReconstructionResult(one, (0,), (0,))
    assert metadata == one


def test_partial_coverage_and_internal_mask(
    tmp_path: Path, grid: RasterMetadata, scene: Path
) -> None:
    with rasterio.open(scene, "r+") as writer:
        usable = np.ones((5, 7), dtype=bool)
        usable[0, 0] = False
        writer.write_mask(usable)
    # Omit the lower-left 3 by 2 tile. One sample in band 3 is also nodata.
    tiles = (t for t in iter_tiles(scene, tile_size=(3, 3)) if t.window != Window(0, 3, 3, 2))
    out = tmp_path / "gaps.tif"
    result = reconstruct_tiles(tiles, out, target=grid)
    assert result == ReconstructionResult(grid, (6, 6, 6), (1, 1, 2))
    data, meta = read_geotiff(out, masked=True)
    assert meta == grid
    assert data.mask[:, 3:, 0:3].all() and data.mask[:, 0, 0].all()
    assert data.mask[2, 3, 5] and not data.mask[1, 3, 5]


def _pair(grid: RasterMetadata) -> tuple[RasterMetadata, RasterTile, RasterTile]:
    m = replace(
        grid, width=5, height=1, count=2, dtype="float32", nodata=-99, band_descriptions=("a", "b")
    )
    a = np.array([[[0, 2, -99, 5, -99]], [[9, 8, 7, 6, 5]]], dtype=m.dtype)
    b = np.array([[[-99, 4, 8, -99, -99]], [[3, 0, 1, 2, 7]]], dtype=m.dtype)
    left = RasterTile(
        a,
        np.ones_like(a, dtype=bool),
        m,
        Window(0, 0, 5, 1),
        SourceGrid.from_metadata(m),
        (2, 1),
        "a",
    )
    right = replace(left, data=b, valid=np.ones_like(b, dtype=bool), tile_id="b")
    left.valid[1, 0, 2:4] = False
    right.valid[1, 0, 1:3] = False
    return m, left, right


@pytest.mark.parametrize(
    ("policy", "a", "b"),
    [
        ("first", [0, 2, 8, 5, -99], [9, 8, -99, 2, 5]),
        ("last", [0, 4, 8, 5, -99], [3, 8, -99, 2, 7]),
        ("mean", [0, 3, 8, 5, -99], [6, 8, -99, 2, 6]),
    ],
)
def test_only_valid_samples_compete(
    tmp_path: Path, grid: RasterMetadata, policy: str, a: list[int], b: list[int]
) -> None:
    target, left, right = _pair(grid)
    before = [left.to_dict(), right.to_dict()]
    out = tmp_path / "combine.tif"
    result = reconstruct_tiles((left, right), out, target=target, aggregation=policy)
    data, metadata = read_geotiff(out)
    assert result == ReconstructionResult(target, (0, 0), (1, 1))
    assert metadata == target and data.dtype == np.float32
    np.testing.assert_array_equal(data, [[a], [b]])
    assert [left.to_dict(), right.to_dict()] == before


def test_disjoint_valid_masks_do_not_conflict(tmp_path: Path, grid: RasterMetadata) -> None:
    target, left, right = _pair(grid)
    left.valid[...] = False
    out = tmp_path / "result.tif"
    result = reconstruct_tiles([left, right], out, target=target)
    assert result.covered_invalid == (3, 2)
    data, _ = read_geotiff(out)
    np.testing.assert_array_equal(data, [[[-99, 4, 8, -99, -99]], [[3, -99, -99, 2, 7]]])


def test_all_invalid_and_nonfinite_data(tmp_path: Path, grid: RasterMetadata) -> None:
    target, left, _ = _pair(grid)
    left.data.fill(np.nan)
    left.data[0, 0, 0] = np.inf
    out = tmp_path / "nodata.tif"
    target = replace(target, nodata=np.nan)
    result = reconstruct_tiles([left], out, target=target, aggregation="mean")
    assert result.uncovered == (0, 0) and result.covered_invalid == (5, 5)
    data, m = read_geotiff(out)
    assert np.isnan(m.nodata) and np.isnan(data).all()


def test_change_product_from_bands_to_classes(
    scene: Path, grid: RasterMetadata, tmp_path: Path
) -> None:
    target = replace(grid, count=1, dtype="uint8", nodata=255, band_descriptions=("class",))
    out = tmp_path / "labels.tif"
    tiles = (
        replace(
            t,
            data=(t.data > 8).astype("uint8"),
            provenance=None,
            metadata=replace(
                t.metadata, dtype="uint8", nodata=255, band_descriptions=target.band_descriptions
            ),
        )
        for t in iter_tiles(scene, tile_size=(3, 3), bands=[1])
    )
    result = reconstruct_tiles(tiles, out, target=target, categorical=True)
    data, m = read_geotiff(out)
    assert m == target and result == ReconstructionResult(target, (0,), (0,))
    np.testing.assert_array_equal(data, (np.arange(35) > 8).reshape(1, 5, 7))


@pytest.mark.parametrize("policy", ["error", "first", "last", "mean"])
def test_duplicate_ids_are_not_overlap(tmp_path: Path, grid: RasterMetadata, policy: str) -> None:
    target, left, right = _pair(grid)
    out = tmp_path / "out.tif"
    with pytest.raises(InvalidEOInputError, match="Duplicate tile ID"):
        reconstruct_tiles(
            [left, replace(right, tile_id="a")], out, target=target, aggregation=policy
        )
    assert list(tmp_path.iterdir()) == []


def test_conflicting_valid_pixels_and_invalid_policies(
    tmp_path: Path, grid: RasterMetadata
) -> None:
    target, left, right = _pair(grid)
    out = tmp_path / "out.tif"
    with pytest.raises(InvalidEOInputError, match="Multiple valid"):
        reconstruct_tiles([left, right], out, target=target)
    for mode, categorical, m in [
        ("sum", False, target),
        ("mean", True, target),
        ("mean", False, grid),
    ]:
        with pytest.raises(InvalidEOInputError):
            reconstruct_tiles(
                [left, right], out, target=m, aggregation=mode, categorical=categorical
            )
    assert list(tmp_path.iterdir()) == []


def test_missing_nodata_and_collision(tmp_path: Path, grid: RasterMetadata) -> None:
    target, left, right = _pair(grid)
    out = tmp_path / "out.tif"
    for nd in (None, 3, 0.1):
        with pytest.raises(InvalidRasterMetadataError):
            reconstruct_tiles(
                [left, right], out, target=replace(target, nodata=nd), aggregation="mean"
            )
    assert list(tmp_path.iterdir()) == []


def test_overflow_fails_without_publishing(tmp_path: Path, grid: RasterMetadata) -> None:
    target, left, _ = _pair(grid)
    target = replace(target, dtype="float64")
    left = replace(left, metadata=target, data=np.full(left.data.shape, np.finfo("float64").max))
    with pytest.raises(GeospatialProcessingError):
        reconstruct_tiles(
            [left, replace(left, tile_id="b")],
            tmp_path / "out.tif",
            target=target,
            aggregation="mean",
        )
    assert list(tmp_path.iterdir()) == []


def test_no_overwrite_even_source_or_sidecar(
    scene: Path, grid: RasterMetadata, tmp_path: Path
) -> None:
    original = scene.read_bytes()
    with pytest.raises(InvalidEOInputError, match="new destination"):
        reconstruct_tiles(iter_tiles(scene, tile_size=(3, 3)), scene, target=grid)
    assert scene.read_bytes() == original
    (tmp_path / "out.tif.msk").write_bytes(b"old")
    with pytest.raises(InvalidEOInputError, match="new destination"):
        reconstruct_tiles([], tmp_path / "out.tif", target=grid)


def test_reject_incompatible_windows_grids_and_products(
    scene: Path,
    tmp_path: Path,
    grid: RasterMetadata,
) -> None:
    first, second, *_ = iter_tiles(scene, tile_size=(2, 3))
    m = second.metadata
    bad = [
        replace(second, window=Window(2.5, 0, 3, 2)),
        replace(second, window=Window(-1, 0, 3, 2)),
        replace(second, window=Window(5, 0, 3, 2)),
        replace(second, window=Window(3, 0, 2, 2)),
        replace(second, source_grid=replace(second.source_grid, width=8)),
        replace(second, metadata=replace(m, transform=Affine.translation(1, 2))),
        replace(second, metadata=replace(m, crs=CRS.from_epsg(3857))),
        replace(second, metadata=replace(m, band_descriptions=("red", "infrared", "green"))),
        replace(second, bands=(1, 3, 2)),
        replace(second, bands=(1, 0, 3)),
        replace(second, valid=second.valid[0]),
        replace(second, valid=second.valid.astype("uint8")),
        replace(second, data=second.data[0]),
        replace(second, data=second.data.astype("uint16")),
        replace(second, metadata=replace(m, nodata=-1)),
        replace(second, provenance=None),
    ]
    for tiles in [[], [None], *[[first, t] for t in bad]]:
        with pytest.raises(EOToolkitError):
            reconstruct_tiles(tiles, tmp_path / "bad.tif", target=grid)
    assert not list(tmp_path.glob(".tiling-*"))
    assert not (tmp_path / "bad.tif").exists()


def test_nan_consistency_and_mean_precision(grid: RasterMetadata, tmp_path: Path) -> None:
    target, first, _ = _pair(grid)
    target = replace(target, nodata=float("nan"))
    values = [1e8, 1.0, -1e8]
    samples = (
        replace(
            first,
            metadata=replace(target, nodata=float("nan")),
            tile_id=str(i),
            data=np.full(first.data.shape, value, dtype=target.dtype),
        )
        for i, value in enumerate(values)
    )
    out = tmp_path / "precision.tif"
    reconstruct_tiles(samples, out, target=target, aggregation="mean")
    actual, _ = read_geotiff(out)
    assert actual[0, 0, 0] == np.float32(1.0 / 3.0)


def test_missing_crs_and_bad_output_metadata(grid: RasterMetadata, tmp_path: Path) -> None:
    for target in [replace(grid, crs=None), replace(grid, dtype="complex64", nodata=None)]:
        with pytest.raises(EOToolkitError):
            reconstruct_tiles([], tmp_path / "out.tif", target=target)
    with pytest.raises(InvalidEOInputError):
        reconstruct_tiles([], "https://example.invalid/out.tif", target=grid)


def test_example(capsys: pytest.CaptureFixture[str]) -> None:
    from runpy import run_path

    example = Path(__file__).resolve().parents[4] / "examples/preprocessing/tiling/round_trip.py"
    run_path(str(example), run_name="__main__")
    assert capsys.readouterr().out.splitlines() == [
        "Uncovered (0, 0)",
        "Covered but invalid (1, 0)",
    ]
