"""Bounded memory: the configured limit reaches GDAL and reads happen in strips."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import rasterio
from rasterio.enums import Resampling
from rasterio.io import DatasetReader
from rasterio.vrt import WarpedVRT

from eo_toolkit.preprocessing.transformations import _warp, transform_raster

WriteTif = Callable[..., Path]


class RecordingVRT(WarpedVRT):  # type: ignore[misc]
    """A WarpedVRT that records its options and the windows it is asked to read."""

    created: list[dict[str, Any]] = []
    windows: list[Any] = []

    def __init__(self, src: Any, **kwargs: Any) -> None:
        RecordingVRT.created.append(kwargs)
        super().__init__(src, **kwargs)

    def read(self, *args: Any, **kwargs: Any) -> Any:
        RecordingVRT.windows.append(kwargs.get("window"))
        return super().read(*args, **kwargs)


@pytest.fixture
def recording(monkeypatch: pytest.MonkeyPatch) -> type[RecordingVRT]:
    RecordingVRT.created, RecordingVRT.windows = [], []
    monkeypatch.setattr(_warp, "WarpedVRT", RecordingVRT)
    return RecordingVRT


def test_memory_limit_is_passed_to_the_warp(
    write_tif: WriteTif, tmp_path: Path, recording: type[RecordingVRT]
) -> None:
    path = write_tif(np.ones((8, 8), dtype="uint8"), nodata=0)
    transform_raster(
        path,
        tmp_path / "out.tif",
        resolution=5,
        resampling=Resampling.nearest,
        warp_mem_limit_mb=7,
    )
    assert recording.created[0]["warp_mem_limit"] == 7
    assert recording.created[0]["add_alpha"] is True


def test_reads_are_bounded_strips_and_the_source_is_never_read_whole(
    write_tif: WriteTif,
    tmp_path: Path,
    recording: type[RecordingVRT],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_full_read(self: DatasetReader, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the source dataset must not be read into NumPy")

    monkeypatch.setattr(DatasetReader, "read", no_full_read)
    # 1024 x 1024 uint8 source; 1 MiB limit -> 512 KiB per strip
    path = write_tif(np.full((1024, 1024), 3, dtype="uint8"), nodata=0)
    meta = transform_raster(
        path,
        tmp_path / "out.tif",
        resolution=10,
        resampling=Resampling.nearest,
        warp_mem_limit_mb=1,
    )
    rows = _warp.strip_rows(meta.width, meta.count, meta.dtype, 1, meta.height)
    assert rows == 256  # (1 MiB / 2) / (1024 columns x 2 bands incl. alpha x 1 byte)
    heights = [int(w.height) for w in recording.windows]
    assert len(heights) == 8 and max(heights) <= rows
    assert all(int(w.width) == meta.width for w in recording.windows)


def test_collision_check_reads_in_strips(
    write_tif: WriteTif, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    windows: list[Any] = []
    original = DatasetReader.read

    def spy(self: DatasetReader, *args: Any, **kwargs: Any) -> Any:
        assert kwargs.get("window") is not None, "full source reads are not allowed"
        windows.append(kwargs["window"])
        return original(self, *args, **kwargs)

    monkeypatch.setattr(DatasetReader, "read", spy)
    path = write_tif(np.full((1024, 1024), 3, dtype="uint8"))
    transform_raster(
        path,
        tmp_path / "out.tif",
        resolution=10,
        dst_nodata=0,
        resampling=Resampling.nearest,
        warp_mem_limit_mb=1,
    )
    assert len(windows) > 1 and all(int(w.height) <= 256 for w in windows)


def test_strip_rows_hand_computed() -> None:
    # 64 MiB limit, 32 MiB usable; 2000 px x (3 bands + alpha) x 4 bytes = 32000 bytes/row
    assert _warp.strip_rows(2000, 3, "float32", 64, 10_000) == 33554432 // 32000
    assert _warp.strip_rows(2000, 3, "float32", 64, 50) == 50
    assert _warp.strip_rows(10**9, 1, "float64", 1, 10) == 1


def test_output_is_a_geotiff_with_the_requested_grid(write_tif: WriteTif, tmp_path: Path) -> None:
    path = write_tif(np.ones((8, 8), dtype="uint8"), nodata=0)
    transform_raster(path, tmp_path / "out.tif", resolution=20, resampling=Resampling.nearest)
    with rasterio.open(tmp_path / "out.tif") as out:
        assert out.driver == "GTiff" and out.res == (20.0, 20.0) and out.shape == (4, 4)
