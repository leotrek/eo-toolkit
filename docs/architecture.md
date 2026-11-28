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
