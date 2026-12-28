# Changelog

## 0.1.0 — Unreleased

- Added geospatial feature extraction (#19) in `eo_toolkit.postprocessing.features`:
  lazy polygonization of categorical GeoTIFFs and arrays, geodesic/equal-area
  polygon areas, streamed RFC 7946 GeoJSON export and an end-to-end
  `extract_features` pipeline. Optional Shapely/PyProj dependencies are isolated
  in the contribution's `requirements.txt`.

- Limited roadmap issues to five relevant labels and exactly one colored difficulty;
  classified open contributions across beginner, intermediate and advanced levels.

- Consolidated 23 planned issues into twelve independent contribution scopes with
  parallel thematic milestones and preserved superseded history.
- Added leaf ownership boundaries, explicit geospatial contracts and isolated
  dependency/test guidance; existing raster APIs, base dependencies and CI unchanged.
- Hardened roadmap publication with read-only audits, contributor/PR protection,
  verified consolidation closures and idempotent updates. No domain algorithms added.

- Initial independent package structure and contributor documentation.
- GeoTIFF reads/writes, selected bands, windows and typed metadata.
- Header-only inspection CLI, synthetic tests and CI/build configuration.
- Prepared Apache-2.0 licensing; public release awaits LeoTrek AI GmbH approval.
