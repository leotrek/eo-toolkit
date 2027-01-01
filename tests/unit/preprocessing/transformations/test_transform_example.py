"""The offline example runs end to end and keeps land-cover classes intact."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from _transform_fixtures import read_all

EXAMPLE = (
    Path(__file__).resolve().parents[4]
    / "examples"
    / "preprocessing"
    / "transformations"
    / "transform_synthetic.py"
)


def test_example_runs_offline(tmp_path: Path) -> None:
    run = subprocess.run(
        [sys.executable, str(EXAMPLE), "--output-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [json.loads(line) for line in run.stdout.splitlines()]
    assert [line["file"] for line in lines] == [
        "reflectance_20m.tif",
        "reflectance_wgs84.tif",
        "landcover_aligned.tif",
    ]
    assert lines[1]["crs"] == "EPSG:4326"
    aligned = read_all(tmp_path / "landcover_aligned.tif")
    assert set(np.unique(aligned)) <= {1, 2, 3, 255}
    assert lines[2]["transform"] == lines[0]["transform"]
