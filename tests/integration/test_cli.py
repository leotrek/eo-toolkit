import json
import subprocess
import sys

from typer.testing import CliRunner

from eo_toolkit import __version__
from eo_toolkit.cli import app

runner = CliRunner()


def test_help_and_version():
    assert runner.invoke(app, ["--help"]).exit_code == 0
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_inspect(raster):
    path = str(raster[0])
    assert "crs:" in runner.invoke(app, ["inspect", path]).stdout
    result = runner.invoke(app, ["inspect", path, "--format", "json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["count"] == 3
    process = subprocess.run(
        [sys.executable, "-m", "eo_toolkit.cli", "inspect", path, "--format", "json"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(process.stdout)["width"] == 5


def test_cli_errors(tmp_path):
    result = runner.invoke(app, ["inspect", str(tmp_path / "missing.tif")])
    assert result.exit_code == 2
    assert "does not exist" in result.stderr
    assert runner.invoke(app, ["inspect", "file", "--format", "xml"]).exit_code == 2


def test_inspect_does_not_read_pixels(raster, monkeypatch):
    from contextlib import contextmanager

    import eo_toolkit.io.geotiff as module

    original = module.open_geotiff

    class HeaderOnly:
        def __init__(self, dataset):
            self.dataset = dataset

        def __getattr__(self, name):
            if name in {"read", "read_masks"}:
                raise AssertionError("Pixel reader must not be accessed")
            return getattr(self.dataset, name)

    @contextmanager
    def headers_only(path):
        with original(path) as dataset:
            yield HeaderOnly(dataset)

    monkeypatch.setattr(module, "open_geotiff", headers_only)
    assert runner.invoke(app, ["inspect", str(raster[0])]).exit_code == 0


def test_cli_processing_error(monkeypatch):
    import eo_toolkit.cli as module
    from eo_toolkit.exceptions import GeospatialProcessingError

    def fail(path):
        raise GeospatialProcessingError("Synthetic failure")

    monkeypatch.setattr(module, "read_metadata", fail)
    result = runner.invoke(app, ["inspect", "source.tif"])
    assert result.exit_code == 1
    assert "Synthetic failure" in result.stderr


def test_runnable_example(raster, tmp_path):
    from pathlib import Path

    from eo_toolkit.io import read_geotiff

    output = tmp_path / "example.tif"
    script = Path(__file__).resolve().parents[2] / "examples" / "read_geotiff.py"
    subprocess.run(
        [sys.executable, str(script), str(raster[0]), str(output)],
        check=True,
        capture_output=True,
        text=True,
    )
    pixels, metadata = read_geotiff(output)
    assert pixels.shape == (1, 4, 5)
    assert metadata.transform == raster[2].transform
    assert metadata.crs == raster[2].crs
