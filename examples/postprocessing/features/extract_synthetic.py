"""Offline example: polygonize a tiny synthetic flood mask and export GeoJSON.

Run from the repository root after installing the optional requirements::

    python -m pip install -r src/eo_toolkit/postprocessing/features/requirements.txt
    python examples/postprocessing/features/extract_synthetic.py --output-dir out

It writes ``synthetic_mask.tif`` (a 40 x 40 uint8 mask in UTM zone 10N with
classes 0 = dry, 1 = open water, 2 = flooded vegetation, 255 = nodata) and
``synthetic_mask.geojson``, then prints the extraction summary. Parameters
come from ``config.json`` next to this script unless ``--config`` is given.
No network access or real imagery is used.
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from rasterio.crs import CRS
from rasterio.transform import from_origin

from eo_toolkit.io import RasterMetadata, write_geotiff
from eo_toolkit.postprocessing.features import AcquisitionMetadata, extract_features

HERE = Path(__file__).resolve().parent


def synthetic_mask() -> tuple[np.ndarray, RasterMetadata]:
    """A river (class 1) with an island hole, a flooded field (class 2) and nodata."""
    mask = np.zeros((40, 40), dtype="uint8")
    rows, cols = np.indices(mask.shape)
    mask[np.abs(rows - (cols * 0.5 + 8)) < 4] = 1  # diagonal river channel
    mask[17:19, 19:21] = 0  # island inside the river (a hole)
    mask[28:36, 4:14] = 2  # flooded field
    mask[30:32, 30:33] = 1  # small pond, removed by min_area_m2
    mask[:, 38:] = 255  # nodata strip outside the scene footprint
    metadata = RasterMetadata(
        crs=CRS.from_epsg(32610),
        transform=from_origin(550_000, 5_270_000, 30, 30),
        width=40,
        height=40,
        count=1,
        dtype="uint8",
        nodata=255,
        band_descriptions=("flood_class",),
    )
    return mask, metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=Path("feature_extraction_example"))
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    raster_path = args.output_dir / "synthetic_mask.tif"
    geojson_path = args.output_dir / "synthetic_mask.geojson"
    for path in (raster_path, geojson_path):
        if path.exists():
            raise SystemExit(f"{path} already exists; choose another --output-dir")

    mask, metadata = synthetic_mask()
    write_geotiff(raster_path, mask, metadata)

    acquisition = None
    if config.get("acquisition"):
        fields = dict(config["acquisition"])
        if fields.get("acquired_at"):
            fields["acquired_at"] = datetime.fromisoformat(fields["acquired_at"])
        acquisition = AcquisitionMetadata(**fields)
    confidence = config.get("confidence")
    if isinstance(confidence, dict):
        confidence = {int(k): v for k, v in confidence.items()}

    summary = extract_features(
        raster_path,
        geojson_path,
        foreground_classes=config["foreground_classes"],
        connectivity=config.get("connectivity", 4),
        min_area_m2=config.get("min_area_m2", 0.0),
        simplify_m=config.get("simplify_m"),
        precision=config.get("precision"),
        confidence=confidence,
        acquisition=acquisition,
    )
    print(json.dumps(summary.to_dict(), indent=2))


if __name__ == "__main__":
    main()
