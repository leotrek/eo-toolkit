# Geospatial feature extraction

Contribution [#19](https://github.com/leotrek/eo-toolkit/issues/19): polygonize
categorical rasters, measure physically meaningful areas and publish RFC 7946
GeoJSON.

- Implementation: `src/eo_toolkit/postprocessing/features/`
- Tests and private synthetic fixtures: `tests/unit/postprocessing/features/`
- Example and configuration: `examples/postprocessing/features/`

See the [contribution specification](../contribution-issues/10-independent-19.md)
and the [shared conventions](../architecture.md).

## Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m pip install -r src/eo_toolkit/postprocessing/features/requirements.txt
```

The base package and every other module import without these requirements.
No `requirements-test.txt` is needed: the tests use only pytest, Rasterio,
NumPy, Shapely and PyProj.

| Dependency | Version | License | Why | Platform cost |
| --- | --- | --- | --- | --- |
| [Shapely](https://shapely.readthedocs.io/) | `>=2.0,<3` | BSD-3-Clause (bundles GEOS, LGPL-2.1) | Geometry validity, `make_valid` repair, topology-preserving simplification, ring orientation | Binary wheels for Linux, macOS and Windows; ~10 MB |
| [PyProj](https://pyproj4.github.io/pyproj/) | `>=3.6,<4` | MIT (bundles PROJ, MIT) | Geodesic area (`Geod`), CRS inspection, WGS84 transformation | Binary wheels with the PROJ database; ~30 MB |

Rasterio (GDAL), NumPy and Affine are already base dependencies.

## Public API

All names are importable from `eo_toolkit.postprocessing.features`.

### `polygonize_raster(path, *, foreground_classes, connectivity=4, band=1) -> FeatureStream`

Lazily polygonizes one band of a local categorical GeoTIFF with
`rasterio.features.shapes` and the dataset's true affine transform. The band is
passed to GDAL as a Rasterio band source, so the raster is never read into a
NumPy array.

- `foreground_classes`: explicit integer classes to include (required).
- `connectivity`: `4` (edge neighbours) or `8` (edge and diagonal neighbours).
- Pixels equal to the band's nodata value are never output; listing the nodata
  value as a class is an error.
- Accepted dtypes: `bool`, `int8`, `int16`, `int32`, `int64`, `uint8`, `uint16`,
  `uint32`. Floating-point rasters are rejected as continuous (classify first);
  `uint64` is rejected because GDAL polygonizes through an int64 buffer.
- GeoTIFFs with an internal mask or alpha band are rejected on this path,
  because honouring them would require reading the mask into memory. Read the
  band and use `polygonize_array` with an explicit `valid_mask`.

### `polygonize_array(array, metadata, *, foreground_classes, connectivity=4, valid_mask=None) -> FeatureStream`

The same for an in-memory `(rows, columns)` or `(1, rows, columns)` array with a
matching single-band `RasterMetadata`. Pixels are excluded when they equal
`metadata.nodata`, are masked in a NumPy masked array (`True` = invalid), or
are `False` in `valid_mask` (`True` = usable). Boolean arrays are converted to
`uint8` (`True` = class 1) and need `metadata.dtype == "uint8"`; other arrays
must match `metadata.dtype` exactly.

### `FeatureStream`

An iterator of GeoJSON-like Feature mappings in the **source CRS**:

```python
{
    "type": "Feature",
    "id": 1,  # 1-based, GDAL output order
    "geometry": {"type": "Polygon", "coordinates": [[(x, y), ...], ...]},
    "properties": {"class_value": 3},
}
```

| Attribute | Meaning |
| --- | --- |
| `crs` | Rasterio `CRS` of every coordinate, or `None` if the raster has none |
| `transform` | Affine transform used for the coordinates |
| `connectivity` | `4` or `8` |
| `foreground_classes` | Sorted tuple of included classes |
| `closed` | `True` once exhausted, failed or closed |

These coordinates are **not** RFC 7946 GeoJSON; never label them as such. Ids are
deterministic for a given raster, class selection and connectivity. File-backed
streams keep the dataset open until exhausted or closed, so use the stream as a
context manager (`with polygonize_raster(...) as stream:`) or call `close()` when
stopping early.

### `geometry_area(geometry, *, crs, unit="m2", method="geodesic") -> float`

Area of a GeoJSON-like Polygon or MultiPolygon (or any object with
`__geo_interface__`) whose coordinates are `(x, y)` in `crs`, meaning longitude
then latitude for geographic CRS. `crs` is required (Rasterio or PyProj CRS,
EPSG code, WKT or PROJ string).

- `unit`: `"m2"`, `"ha"` (10,000 m²) or `"km2"` (1,000,000 m²).
- `method="geodesic"` (default): coordinates are transformed to the CRS's own
  geodetic system with explicit `always_xy` axis order, and each ring is
  measured on that CRS's ellipsoid with `pyproj.Geod` (Karney's algorithm).
  Edges are interpreted as geodesics. Straight edges of projected inputs are
  densified to at most 1 km (in the projected CRS) before transformation so the
  geodesic edges follow them closely. Non-metre projected units (for example
  US survey feet) are handled through the CRS definition.
- `method="planar"`: the shoelace area in the CRS itself, converted to m² from
  the CRS linear unit. Permitted only for projections whose PROJ method is in
  `EQUAL_AREA_METHODS` (Albers, Lambert Azimuthal and Cylindrical Equal Area,
  Equal Earth, Mollweide, Sinusoidal, Interrupted Goode Homolosine). Geographic
  CRS, unknown CRS and non-equal-area projections such as UTM are rejected.
- Holes are subtracted by absolute ring area, so ring orientation does not
  matter. An empty geometry returns `0.0`. The result is finite and
  nonnegative.

### `write_feature_collection(features, destination, *, source_crs, precision=None) -> ExportSummary`

Streams any iterable of Feature mappings with Point, Polygon or MultiPolygon
geometries in `source_crs` to a UTF-8 RFC 7946 FeatureCollection. It is
independent of polygonization.

- Coordinates are transformed to WGS84 longitude, latitude with PyProj
  (`always_xy=True`). No legacy `crs` member is written, and no collection
  `bbox` (a bbox can be misleading across the antimeridian and needs an extra
  pass).
- Feature `id` (string or integer) and `properties` (strict JSON: no NaN or
  Infinity, string keys) are preserved, as are holes and geometry types.
  Polygon rings are written with the RFC 7946 right-hand rule.
- `precision` rounds coordinates only when given. A ring that collapses or a
  polygon that becomes invalid after transformation or rounding is rejected.
- Features are consumed one at a time and written to a temporary sibling file
  (`.<name>.*.tmp`), which is moved into place only after the whole collection
  succeeds. An existing destination is refused, and on any error no destination
  file is created and the temporary file is removed.
- Empty input writes a valid empty collection.

`ExportSummary(destination: Path, feature_count: int)`.

### `extract_features(source, destination, *, foreground_classes, connectivity=4, min_area_m2=0.0, simplify_m=None, raster_metadata=None, valid_mask=None, confidence=None, acquisition=None, precision=None) -> FeatureSummary`

End-to-end extraction, one feature at a time:

1. Polygonize a GeoTIFF path lazily, or an array with `raster_metadata`
   (and optional `valid_mask`). A CRS is required.
2. Validate each geometry. Invalid ones (for example the "bowtie" GDAL produces
   for diagonal pixels with 8-connectivity) are repaired with Shapely
   `make_valid`, keeping their polygonal parts; the id is listed in
   `repaired_ids`. A geometry with no polygonal area left is dropped and listed
   in `collapsed_ids`.
3. Drop features whose geodesic area is below `min_area_m2`.
4. Optionally simplify with a tolerance in metres (topology-preserving). The
   tolerance is converted to the CRS unit for projected CRS; geographic CRS are
   simplified in a local azimuthal equidistant projection around each feature.
   The result is re-validated.
5. Write with `write_feature_collection`.

Each output feature keeps its polygonization `id` and has these properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `class_value` | int | Raster class |
| `area_m2` | float | Geodesic area after any simplification |
| `area_ha` | float | `area_m2 / 10,000` |
| `confidence` | float | Only when given: a score in [0, 1], or a per-class mapping (classes without a score get no property) |
| `acquisition` | object | Only when given: `AcquisitionMetadata.to_properties()` |

### Records

`AcquisitionMetadata(sensor=None, platform=None, acquired_at=None, product_id=None, extra={})`:
optional provenance. `acquired_at` must be a timezone-aware `datetime` and is
written as ISO 8601; `extra` holds further JSON-compatible fields.

`FeatureSummary` fields: `destination`, `source_crs`, `feature_count`,
`class_counts` (class to count), `total_area_m2`, `filtered_min_area`,
`repaired_ids`, `collapsed_ids`. `to_dict()` returns strict JSON.

## Example

`examples/postprocessing/features/extract_synthetic.py` builds a 40 x 40 uint8
flood mask in UTM zone 10N (classes 0 dry, 1 open water, 2 flooded vegetation,
255 nodata), writes it as a GeoTIFF and extracts it with the parameters in
`config.json`. It is fully offline:

```bash
python examples/postprocessing/features/extract_synthetic.py --output-dir out
```

Expected result: two features. The river (class 1) keeps its island as a hole,
the flooded field is class 2, and a small pond is removed by
`min_area_m2: 10000` (`filtered_min_area: 1`). The output ids are 1 and 3,
because ids are preserved from polygonization.

In Python:

```python
from eo_toolkit.postprocessing.features import (
    extract_features,
    geometry_area,
    polygonize_raster,
    write_feature_collection,
)

with polygonize_raster("mask.tif", foreground_classes=[1]) as stream:
    for feature in stream:  # source-CRS coordinates
        print(feature["id"], geometry_area(feature["geometry"], crs=stream.crs, unit="ha"))

summary = extract_features(
    "mask.tif", "water.geojson", foreground_classes=[1], min_area_m2=900, simplify_m=15
)
```

## Resource costs

- **Path API:** no NumPy copy of the raster. GDAL reads the band row by row
  through its block cache (`GDAL_CACHEMAX`), but it keeps every open polygon in
  memory until it closes. Memory therefore depends on connected-region
  complexity (number and boundary length of regions), not only on raster size,
  and it is not bounded by any window size. A raster with a few large regions
  is cheap; a noisy, speckled mask with millions of tiny regions is not. The
  raster is not tiled, so there are no seam artifacts or split polygons.
- **Array API:** the array is already in memory; one boolean mask of the same
  shape is allocated, plus a `uint8` copy for boolean input.
- **Area and export:** per-feature work proportional to vertex count (projected
  edges are densified to at most 1 km for geodesic area). Nothing is sorted or
  buffered across features.
- **Disk:** the export writes one temporary file the size of the final output
  in the destination directory.

## Failure policy

| Situation | Behaviour |
| --- | --- |
| Missing file, wrong band, float or `uint64` dtype, bad classes or connectivity, nodata listed as a class, internal mask (path API) | `InvalidEOInputError` before any output |
| Not a GeoTIFF | `UnsupportedDataFormatError` |
| Array shape or dtype not matching `RasterMetadata`; missing CRS for area or extraction | `InvalidRasterMetadataError` |
| Malformed geometry, unclosed or degenerate ring, non-finite coordinate, non-JSON property, invalid id | `InvalidEOInputError` |
| Planar area in a geographic or non-equal-area CRS; antimeridian, pole or larger-than-hemisphere geometry; transformation failure; ring collapse after rounding | `GeospatialProcessingError` |
| Existing destination | Refused; the file is not touched |
| Any failure during export | No destination file; temporary file removed |
| Empty or all-nodata raster | Valid empty FeatureCollection |

Source data is never modified.

## Scientific and measurement limitations

- Polygon boundaries follow pixel edges; area accuracy is limited by the raster
  resolution and classification, not by the geometry code.
- Geodesic areas treat each edge as a geodesic. For projected inputs, edges are
  densified to 1 km first, so the difference from the projected straight line
  is negligible for typical EO pixel sizes.
- Geometries that cross the antimeridian, encircle a pole, or have a part larger
  than half the ellipsoid are rejected rather than measured or exported. Split
  them first. The exporter does not split geometries automatically.
- Simplification can merge narrow features; repaired or collapsed ids are
  reported in the summary so callers can audit them.
- Planar area is only offered for equal-area projections; other projections can
  distort area by several percent or more (UTM scale factor alone is 0.9996 on
  the central meridian).

## Tests

Run the contribution's tests on their own:

```bash
python -m pytest -o addopts= tests/unit/postprocessing/features
```

They are offline and deterministic. They build tiny GeoTIFFs and arrays and
cover:

- holes, disconnected regions and diagonal adjacency (4 and 8 connectivity)
- multi-class and excluded classes, nodata, rotated affines
- round-trip rasterization against the source classes
- no full-array reads, and dataset release on early close and exhaustion
- exact unit conversions, hole subtraction in every ring order, MultiPolygons
- geodesic areas cross-checked against an independent `pyproj.Geod` calculation
- planar rejections, antimeridian and pole policy
- strict JSON, WGS84 control points and axis order, Unicode properties
- generator failure, rounding collapse, and a GeoTIFF-to-GeoJSON round trip

Without Shapely and PyProj installed, these tests skip via
`pytest.importorskip`, so the base CI is unaffected.

## References

- [Rasterio vector feature extraction](https://rasterio.readthedocs.io/en/stable/topics/features.html)
- [PyProj Geod area calculations](https://pyproj4.github.io/pyproj/stable/api/geod.html)
  (C. F. F. Karney, "Algorithms for geodesics", *J. Geodesy* 87, 2013)
- [RFC 7946 GeoJSON specification](https://www.rfc-editor.org/rfc/rfc7946)
- [Shapely `make_valid`](https://shapely.readthedocs.io/en/stable/reference/shapely.make_valid.html)
