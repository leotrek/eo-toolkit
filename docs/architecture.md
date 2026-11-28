# Architecture

The `io` package owns Rasterio integration and metadata validation. The frozen
`RasterMetadata` contains no raster arrays and derives bounds and resolution from
the grid so those values cannot drift. CRS may be missing when inspecting an
unreferenced source; georeferenced writes require it. Non-finite nodata serializes
as named strings to keep JSON strict. All bands share one dtype and nodata value.

Read functions return arrays plus metadata for precisely that subset. Windows use
integer pixel coordinates and preserve affine transforms, including rotation.
No resampling, reprojection or implicit dtype conversion occurs. Rasterio context
managers close resources. Full reads allocate selected pixels; window reads bound
allocations, although GDAL may read/cache underlying blocks. Callers control their
own iteration; there is no scheduler or orchestration layer.

Writing accepts band-first arrays or single-band 2D arrays. Existing paths are
refused. Writes are not transactional: failed writes may leave partial files,
which callers should inspect or remove. File existence checks do not protect
against concurrent writers. Use distinct output paths per worker.

The metadata contract preserves CRS, grid, nodata and descriptions, not all GDAL
tags, masks, color interpretation, palettes or overviews. Masked arrays require an
explicit fill decision. No network acquisition is performed. Reserved namespaces
provide boundaries for future contributions and must remain independent of
proprietary LeoTrek components. Domain modules should use the shared I/O contract
without importing the CLI. The CLI delegates to public APIs and reads headers only.

## Stable shared conventions

| Contract | Convention |
| --- | --- |
| Raster arrays | `(bands, rows, columns)`; writing also accepts a single-band 2D array. |
| Band order | 1-based indexes in caller order; descriptions follow selection. No implicit physical wavelength mapping. |
| CRS | Rasterio `CRS`; absent CRS is inspectable, but georeferenced writes require one. Coordinates and resolution use CRS units. |
| Affine | Maps pixel corners `(column, row)` to `(x, y)`; window transforms include offset, including rotated grids. |
| Bounds | `(left, bottom, right, top)`, axis-aligned in the declared CRS. Catalog bboxes and GeoJSON are WGS84 longitude/latitude. |
| Nodata | One homogeneous dtype/nodata across bands; `None` means no numeric sentinel, not universal validity. NaN is permitted for floats. |
| Masks | NumPy masked-array `True` means invalid; a contribution's boolean valid mask uses `True` for usable pixels. Combine original validity and algorithm-specific invalidity. Zero is not implicitly nodata. |
| Windows | `Window(col_off, row_off, width, height)`, nonnegative integer offsets, positive integer size, wholly inside source. |
| Metadata | `RasterMetadata` preserves CRS, affine, dimensions, count, dtype, nodata and band descriptions; bounds/resolution are derived. |
| JSON | `to_dict()` returns strict JSON-compatible headers; nonfinite nodata becomes `NaN`, `Infinity` or `-Infinity` strings. |
| Errors | `EOToolkitError` with invalid input, unsupported format, invalid metadata and geospatial processing subclasses. |
| Formats | Foundation opens local GeoTIFF only; arrays plus metadata are the in-memory interchange. Use Rasterio directly for remote COG, reprojection and incremental writes. |

Acquisition timestamps, sensor IDs, radiometric scales/offsets, units, asset URLs
and algorithm parameters belong in contribution-local typed records and JSON
provenance sidecars. They are not implicit `RasterMetadata` fields. Additional
source tags and internal validity masks are not automatically written by the
foundation. Contributors must explicitly preserve applicable metadata and state
which source fields their output supports. No new shared interface is necessary
to start any of the twelve contributions.

## Parallel ownership

The [roadmap](roadmap.md) assigns twelve leaf implementation directories. Each
owns matching tests with private synthetic fixtures, examples and a separate page
under `docs/contributions`. Leaf packages may add their own `__init__.py` and
module entry points; do not require parent-package re-exports, a central CLI change
or a registry. No domain algorithms are implemented by these reserved boundaries.
Tiling owns reconstruction, multispectral owns selection plus normalization,
indices owns all four formulas, transformations owns resampling plus reprojection,
multisensor owns its own direct Rasterio alignment, and features owns polygonization,
area and GeoJSON. VIIRS exports its own point GeoJSON. Small private adapters may
be duplicated to avoid dependencies between unfinished contributions.

Only the current foundation and established third-party libraries may be shared
prerequisites. No eo-models, eo-workflows, other LeoTrek package or proprietary
service is required. Standard EO formats and explicit documented contracts provide
interoperability. See [development](development.md) for isolated optional dependencies.
