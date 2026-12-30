"""Offline example: resample, reproject and align tiny synthetic rasters.

Run from the repository root (no optional requirements are needed)::

    python examples/preprocessing/transformations/transform_synthetic.py --output-dir out

It writes three synthetic inputs in UTM zone 10N and three outputs:

* ``reflectance_20m.tif``: a 10 m float reflectance band averaged to 20 m;
* ``reflectance_wgs84.tif``: the same band reprojected to WGS84 with bilinear;
* ``landcover_aligned.tif``: a 30 m land-cover map aligned to the 20 m grid
  with nearest (categorical, so no new classes appear).

Parameters come from ``config.json`` next to this script unless ``--config``
is given. Each output's metadata is printed as JSON. No network access or real
imagery is used.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.transform import from_origin

from eo_toolkit.io import RasterMetadata, read_metadata, write_geotiff
from eo_toolkit.preprocessing.transformations import transform_raster

HERE = Path(__file__).resolve().parent
UTM10 = CRS.from_epsg(32610)


def write_inputs(folder: Path) -> tuple[Path, Path]:
    """A 60 x 60 reflectance gradient at 10 m and a 20 x 20 land-cover map at 30 m."""
    rows, cols = np.indices((60, 60))
    reflectance = (0.05 + 0.004 * cols + 0.001 * rows).astype("float32")
    reflectance[25:30, 25:30] = -9999.0  # cloud gap
    refl_path = folder / "reflectance_10m.tif"
    write_geotiff(
        refl_path,
        reflectance,
        RasterMetadata(
            crs=UTM10,
            transform=from_origin(550_000, 5_270_000, 10, 10),
            width=60,
            height=60,
            count=1,
            dtype="float32",
            nodata=-9999.0,
            band_descriptions=("red",),
        ),
    )
    landcover = np.full((20, 20), 1, dtype="uint8")  # 1 = forest
    landcover[:, 10:] = 2  # 2 = water
    landcover[15:, :5] = 3  # 3 = urban
    lc_path = folder / "landcover_30m.tif"
    write_geotiff(
        lc_path,
        landcover,
        RasterMetadata(
            crs=UTM10,
            transform=from_origin(550_000, 5_270_000, 30, 30),
            width=20,
            height=20,
            count=1,
            dtype="uint8",
            nodata=255,
            band_descriptions=("landcover",),
        ),
    )
    return refl_path, lc_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=Path("transformations_example"))
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    limit = int(config["warp_mem_limit_mb"])
    args.output_dir.mkdir(parents=True, exist_ok=True)
    refl, landcover = write_inputs(args.output_dir)

    resample = config["resample_10m_to_20m"]
    out_20m = args.output_dir / "reflectance_20m.tif"
    transform_raster(
        refl,
        out_20m,
        resolution=resample["resolution"],
        resampling=Resampling[resample["resampling"]],
        warp_mem_limit_mb=limit,
    )
    reproject = config["reproject_to_wgs84"]
    transform_raster(
        refl,
        args.output_dir / "reflectance_wgs84.tif",
        dst_crs=reproject["dst_crs"],
        resampling=Resampling[reproject["resampling"]],
        warp_mem_limit_mb=limit,
    )
    align = config["align_classes_to_reference"]
    transform_raster(
        landcover,
        args.output_dir / "landcover_aligned.tif",
        target=read_metadata(out_20m),
        resampling=Resampling[align["resampling"]],
        categorical=align["categorical"],
        warp_mem_limit_mb=limit,
    )
    for name in ("reflectance_20m.tif", "reflectance_wgs84.tif", "landcover_aligned.tif"):
        meta = read_metadata(args.output_dir / name)
        print(json.dumps({"file": name, **meta.to_dict()}))


if __name__ == "__main__":
    main()
