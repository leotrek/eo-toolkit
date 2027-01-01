"""Instrument reads, writes, allocations and early exits without timing assertions."""

import math
import weakref
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import rasterio
from rasterio.windows import Window

from eo_toolkit.exceptions import GeospatialProcessingError, InvalidEOInputError
from eo_toolkit.io import RasterMetadata, read_metadata
from eo_toolkit.preprocessing.tiling import RasterTile, iter_tiles, reconstruct_tiles


class _Dataset:
    """Observe the real requests crossing Rasterio's Python boundary."""

    def __init__(self, dataset: Any, log: Counter[str], source: bool) -> None:
        self.dataset = dataset
        self.log = log
        self.source = source

    def __getattr__(self, name: str) -> Any:
        return getattr(self.dataset, name)

    def __enter__(self) -> "_Dataset":
        self.dataset.__enter__()
        return self

    def __exit__(self, *args: Any) -> None:
        self.dataset.__exit__(*args)

    def read(self, *, window: Window, **kwargs: Any) -> np.ndarray:
        key = "source" if self.source else "scratch"
        self.log[key] += 1
        self.log[key + "_area"] = max(self.log[key + "_area"], window.height * window.width)
        return self.dataset.read(window=window, **kwargs)

    def write(self, data: np.ndarray, *, window: Window) -> None:
        self.log["write_area"] = max(self.log["write_area"], window.height * window.width)
        self.dataset.write(data, window=window)


def _track_allocations(monkeypatch: pytest.MonkeyPatch, log: Counter[str]) -> None:
    def watch(factory: Any) -> Any:
        def make(*args: Any, **kwargs: Any) -> np.ndarray:
            result = factory(*args, **kwargs)
            log["allocated_samples"] = max(log["allocated_samples"], result.size)
            return result

        return make

    for name in (
        "zeros",
        "empty",
        "ones",
        "full",
        "zeros_like",
        "empty_like",
        "ones_like",
        "full_like",
    ):
        monkeypatch.setattr(np, name, watch(getattr(np, name)))


@pytest.mark.parametrize(("h", "w"), [(257, 263), (1025, 1031)])
def test_window_bounds_independent_of_scene_size(
    tmp_path: Path, grid: RasterMetadata, monkeypatch: pytest.MonkeyPatch, h: int, w: int
) -> None:
    # Sparse, valid zeroes. Creating the fixture also requires no scene-sized array.
    source = tmp_path / "source.tif"
    with rasterio.open(
        source,
        "w",
        driver="GTiff",
        height=h,
        width=w,
        count=2,
        dtype="float32",
        crs=grid.crs,
        transform=grid.transform,
        tiled=True,
        blockxsize=128,
        blockysize=128,
        sparse_ok=True,
    ):
        pass
    target = read_metadata(source)
    log: Counter[str] = Counter()
    datasets = []
    original_open = rasterio.open

    def observe(path: Path, *args: Any, **kwargs: Any) -> _Dataset:
        raw = original_open(path, *args, **kwargs)
        datasets.append(raw)
        if path == source:
            log["opens"] += 1
        return _Dataset(raw, log, path == source)

    monkeypatch.setattr(rasterio, "open", observe)
    _track_allocations(monkeypatch, log)
    result = reconstruct_tiles(
        iter_tiles(source, tile_size=(64, 80)),
        tmp_path / "out.tif",
        target=target,
        aggregation="mean",
    )
    assert result.uncovered == result.covered_invalid == (0, 0)
    assert log["opens"] == 1 and all(ds.closed for ds in datasets)
    assert log["source"] == math.ceil(h / 64) * math.ceil(w / 80)
    assert log["source_area"] == 64 * 80
    assert log["scratch_area"] == log["write_area"] == 128**2
    assert 0 < log["allocated_samples"] <= 2 * 128**2
    assert not list(tmp_path.glob(".tiling-*"))


def test_iteration_releases_pixels_and_closes_early(
    scene: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = rasterio.open
    readers = []

    def track(path: Path) -> Any:
        readers.append(original(path))
        return readers[-1]

    monkeypatch.setattr(rasterio, "open", track)
    stream = iter_tiles(scene, tile_size=(2, 2))
    assert not readers
    first = next(stream)
    assert len(readers) == 1 and not readers[0].closed
    refs = (weakref.ref(first.data), weakref.ref(first.valid))
    del first
    next(stream)
    assert all(ref() is None for ref in refs)
    stream.close()
    assert readers[0].closed
    list(iter_tiles(scene, tile_size=(3, 3)))
    assert readers[-1].closed


def test_read_failure_closes_source(scene: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    original = rasterio.open(scene)
    reader = _Dataset(original, Counter(), True)

    def fail(**_kwargs: Any) -> None:
        raise OSError("read failed")

    monkeypatch.setattr(reader, "read", fail)
    monkeypatch.setattr(rasterio, "open", lambda _: reader)
    with pytest.raises(GeospatialProcessingError):
        next(iter_tiles(scene, tile_size=(2, 2)))
    assert original.closed


def test_source_and_scratch_cleaned_after_rejected_tile(
    scene: Path, grid: RasterMetadata, tmp_path: Path
) -> None:
    closed = []

    def repeat() -> Iterator[RasterTile]:
        try:
            tile = next(iter_tiles(scene, tile_size=(3, 4)))
            yield tile
            yield tile
        finally:
            closed.append(True)

    with pytest.raises(InvalidEOInputError, match="Duplicate"):
        reconstruct_tiles(repeat(), tmp_path / "out.tif", target=grid)
    assert closed and not (tmp_path / "out.tif").exists()
    assert not list(tmp_path.glob(".tiling-*"))


def test_iterable_failure_and_payload_release(
    scene: Path, grid: RasterMetadata, tmp_path: Path
) -> None:
    def failing() -> Iterator[RasterTile]:
        tile = next(iter_tiles(scene, tile_size=(2, 3)))
        previous = weakref.ref(tile.data)
        yield tile
        del tile
        assert previous() is None
        raise RuntimeError("derived tile producer failed")

    with pytest.raises(RuntimeError, match="producer failed"):
        reconstruct_tiles(failing(), tmp_path / "out.tif", target=grid)
    assert not (tmp_path / "out.tif").exists() and not list(tmp_path.glob(".tiling-*"))


def test_concurrent_file_survives(scene: Path, grid: RasterMetadata, tmp_path: Path) -> None:
    out = tmp_path / "result.tif"

    def race() -> Iterator[RasterTile]:
        yield from iter_tiles(scene, tile_size=(2, 3))
        out.write_bytes(b"other writer")

    with pytest.raises(GeospatialProcessingError):
        reconstruct_tiles(race(), out, target=grid)
    assert out.read_bytes() == b"other writer"
    assert not list(tmp_path.glob(".tiling-*"))
