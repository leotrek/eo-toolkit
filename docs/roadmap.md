# Roadmap

## Implemented foundation

Local GeoTIFF reads/writes, selected bands and integer windows; typed raster
metadata, CRS/affine/nodata/descriptions and strict JSON serialization; common
exceptions and header-only CLI. Existing APIs and CI are preserved.

## Twelve independent contributions — not implemented

All contributions can progress simultaneously. None depends on another open issue,
eo-models, eo-workflows or any other LeoTrek repository. Each uses the current
foundation or established third-party libraries directly. Every assigned directory
owns its implementation, tests/fixtures, examples, optional dependency files and
[documentation](contributions/). Milestones are parallel technical categories.

### EO Data Acquisition

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#2](https://github.com/leotrek/eo-toolkit/issues/2) | Sentinel-2 data acquisition | `src/eo_toolkit/acquisition/sentinel2/` |
| [#4](https://github.com/leotrek/eo-toolkit/issues/4) | Landsat data acquisition | `src/eo_toolkit/acquisition/landsat/` |
| [#3](https://github.com/leotrek/eo-toolkit/issues/3) | VIIRS active fire data acquisition | `src/eo_toolkit/acquisition/viirs/` |

### EO Preprocessing

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#5](https://github.com/leotrek/eo-toolkit/issues/5) | memory-efficient raster tiling and reconstruction | `src/eo_toolkit/preprocessing/tiling/` |
| [#6](https://github.com/leotrek/eo-toolkit/issues/6) | multispectral image preprocessing | `src/eo_toolkit/preprocessing/multispectral/` |
| [#8](https://github.com/leotrek/eo-toolkit/issues/8) | cloud and cloud-shadow masking | `src/eo_toolkit/preprocessing/cloud_masking/` |

### Spectral Analysis

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#11](https://github.com/leotrek/eo-toolkit/issues/11) | spectral indices for EO imagery | `src/eo_toolkit/spectral/indices/` |

### Geospatial Transformations

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#9](https://github.com/leotrek/eo-toolkit/issues/9) | geospatial raster transformations | `src/eo_toolkit/preprocessing/transformations/` |

### Multisensor Data Preparation

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#15](https://github.com/leotrek/eo-toolkit/issues/15) | multisensor EO data preparation | `src/eo_toolkit/fusion/multisensor/` |

### Geospatial Products

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#19](https://github.com/leotrek/eo-toolkit/issues/19) | geospatial feature extraction | `src/eo_toolkit/postprocessing/features/` |

### Data Replay and Benchmarking

| Issue | Contribution | Implementation directory |
| --- | --- | --- |
| [#22](https://github.com/leotrek/eo-toolkit/issues/22) | historical EO data replay | `src/eo_toolkit/replay/historical/` |
| [#23](https://github.com/leotrek/eo-toolkit/issues/23) | EO processing performance benchmarking | `benchmarks/eo_processing/` |

## Boundaries and maintenance

See [architecture](architecture.md) for existing shared interfaces and geospatial
conventions and [development](development.md) for isolated dependency/test commands.
Do not add shared infrastructure or depend on unfinished domain modules. Small
private adapters and fixtures may be duplicated to preserve independence.
Tests must use deterministic synthetic data and mocked services; no internet,
credentials, external imagery or specialized hardware. Benchmark measurements
are opt-in; no unmeasured device claims. ML, orchestration, distributed execution,
satellite scheduling/network simulation and proprietary integrations are outside scope.

The [issue specifications](contribution-issues/),
[verified publication record](contribution-issues/published.json)
and [consolidation audit](contribution-issues/audit.json) retain actual issue identities
and superseded history. Archived drafts are historical, not current requirements.
The authenticated publisher audits before writes and protects assigned, discussed
or PR-linked issues. Run one publisher at a time; see its README.
No package publication or public release approval is implied.
