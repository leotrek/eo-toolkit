"""Run: python examples/read_geotiff.py input.tif output.tif"""

import argparse

from rasterio.windows import Window

from eo_toolkit.io import metadata_from_dataset, open_geotiff, read_geotiff, write_geotiff


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("output")
    args = parser.parse_args()
    with open_geotiff(args.input) as dataset:
        metadata = metadata_from_dataset(dataset)
        print(metadata.to_dict())
    window = Window(0, 0, min(256, metadata.width), min(256, metadata.height))
    pixels, subset = read_geotiff(args.input, bands=[1], window=window)
    write_geotiff(args.output, pixels, subset)


if __name__ == "__main__":
    main()
