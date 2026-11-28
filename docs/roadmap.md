# Roadmap

## Implemented foundation

Local GeoTIFF I/O, selected bands and integer windows; typed raster metadata;
header-only CLI inspection; synthetic tests; packaging and quality checks.

## Contribution roadmap — not implemented

The issues below describe future public contribution work. An issue link does not
mean the capability has been implemented. Dependencies are prerequisites for the
scope described in each issue; some kernels can be developed before their
integration dependencies. Milestones group capabilities, not delivery dates or a
strict chronological implementation order (cloud masking needs resampling within
the same milestone). No contributors are assigned.

### v0.2.0 EO Acquisition

| Issue | Contribution | Dependencies |
| --- | --- | --- |
| [#1](https://github.com/leotrek/eo-toolkit/issues/1) | Implement a generic STAC catalog client | None |
| [#2](https://github.com/leotrek/eo-toolkit/issues/2) | Implement Sentinel-2 imagery acquisition | [#1](https://github.com/leotrek/eo-toolkit/issues/1) |
| [#3](https://github.com/leotrek/eo-toolkit/issues/3) | Implement VIIRS active fire data acquisition | None |
| [#4](https://github.com/leotrek/eo-toolkit/issues/4) | Implement Landsat imagery acquisition | [#1](https://github.com/leotrek/eo-toolkit/issues/1), [#2](https://github.com/leotrek/eo-toolkit/issues/2) |

### v0.3.0 EO Preprocessing

| Issue | Contribution | Dependencies |
| --- | --- | --- |
| [#5](https://github.com/leotrek/eo-toolkit/issues/5) | Implement memory-efficient raster tiling | None |
| [#6](https://github.com/leotrek/eo-toolkit/issues/6) | Implement multispectral band selection | None |
| [#7](https://github.com/leotrek/eo-toolkit/issues/7) | Implement EO raster normalization | None |
| [#8](https://github.com/leotrek/eo-toolkit/issues/8) | Implement Sentinel-2 cloud and cloud-shadow masking | [#9](https://github.com/leotrek/eo-toolkit/issues/9) |
| [#9](https://github.com/leotrek/eo-toolkit/issues/9) | Implement multispectral raster resampling | None |
| [#10](https://github.com/leotrek/eo-toolkit/issues/10) | Implement raster reprojection utilities | [#9](https://github.com/leotrek/eo-toolkit/issues/9) |

### v0.4.0 Spectral Analysis

| Issue | Contribution | Dependencies |
| --- | --- | --- |
| [#11](https://github.com/leotrek/eo-toolkit/issues/11) | Implement Normalized Difference Vegetation Index (NDVI) | None |
| [#12](https://github.com/leotrek/eo-toolkit/issues/12) | Implement Normalized Burn Ratio (NBR) | None |
| [#13](https://github.com/leotrek/eo-toolkit/issues/13) | Implement Differenced Normalized Burn Ratio (dNBR) | [#12](https://github.com/leotrek/eo-toolkit/issues/12) |
| [#14](https://github.com/leotrek/eo-toolkit/issues/14) | Implement Normalized Difference Moisture Index (NDMI) | None |

### v0.5.0 Multisensor Fusion

| Issue | Contribution | Dependencies |
| --- | --- | --- |
| [#15](https://github.com/leotrek/eo-toolkit/issues/15) | Implement spatial alignment of multisensor EO imagery | [#9](https://github.com/leotrek/eo-toolkit/issues/9), [#10](https://github.com/leotrek/eo-toolkit/issues/10) |
| [#16](https://github.com/leotrek/eo-toolkit/issues/16) | Implement temporal matching of EO observations | None |
| [#17](https://github.com/leotrek/eo-toolkit/issues/17) | Implement optical and thermal raster stacking | [#15](https://github.com/leotrek/eo-toolkit/issues/15) |

### v0.6.0 Geospatial Products

| Issue | Contribution | Dependencies |
| --- | --- | --- |
| [#18](https://github.com/leotrek/eo-toolkit/issues/18) | Implement georeferenced tile reconstruction | [#5](https://github.com/leotrek/eo-toolkit/issues/5) |
| [#19](https://github.com/leotrek/eo-toolkit/issues/19) | Implement raster mask polygonization | None |
| [#20](https://github.com/leotrek/eo-toolkit/issues/20) | Implement geographic area calculation | None |
| [#21](https://github.com/leotrek/eo-toolkit/issues/21) | Implement GeoJSON export utilities | [#19](https://github.com/leotrek/eo-toolkit/issues/19) |

### v0.7.0 Replay and Benchmarking

| Issue | Contribution | Dependencies |
| --- | --- | --- |
| [#22](https://github.com/leotrek/eo-toolkit/issues/22) | Implement historical EO dataset replay | None |
| [#23](https://github.com/leotrek/eo-toolkit/issues/23) | Implement EO data processing benchmarks | None |

## Contribution standards and scope

Every capability needs public API types, deterministic offline tests, usage/API
documentation, dependency review and source attribution. Preserve geospatial
metadata and nodata, avoid unnecessary allocations and document memory limits.
Keep ARM64/AMD64 portability and constrained hardware in mind without claiming
untested device support. Follow [CONTRIBUTING.md](../CONTRIBUTING.md).

Wildfire motivates the initial use case; APIs should remain useful for flood,
maritime and vegetation applications. Orchestration, training frameworks,
distributed runtimes and satellite scheduling remain outside this roadmap.
Public release requires LeoTrek AI GmbH approval; no automatic PyPI publishing.

## Roadmap maintenance

Individual issue bodies and their manifest are in [contribution-issues/](contribution-issues/).
[Published records](contribution-issues/published.json) store actual issue numbers,
URLs, labels, milestones and dependencies. The
[publisher](../scripts/publish_contribution_issues.py) checks all open and closed
issues by stable marker and exact title, preserves existing labels, creates only
missing labels/milestones/issues, and reconciles bodies/dependencies. Run one
publisher at a time with authenticated `gh`; see the maintenance README before
rerunning, since marked issue descriptions are managed by these drafts.
