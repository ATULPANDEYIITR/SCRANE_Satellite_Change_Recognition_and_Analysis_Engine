# SCRANE
### Satellite Change Recognition and Analysis Engine

SCRANE compares two **already co-registered** Earth-observation rasters, quantifies spectral change, groups detections into regions, and exports geospatial evidence. Version 1.2 extends the v1.1 analytical workflow with per-band radiometric shift diagnostics in every analysis report and the browser workbench.

SCRANE is an analytical screening tool, not a trained semantic classifier or a substitute for expert interpretation. Differences can be caused by genuine land-cover change, misregistration, seasonality, illumination, atmospheric effects, cloud/shadow, sensor calibration or processing differences.

## Capabilities

### Advanced scoring methods

| Method | Score | Best use / caveat |
|---|---|---|
| Absolute RMSE | Root-mean-square band difference | Direct change in source units; sensitive to radiometric offsets |
| Relative | Mean absolute delta divided by absolute before + after | More scale-aware; unstable near zero signal is bounded by epsilon |
| Cosine | Spectral angle in radians | Spectral-shape differences; low-magnitude vectors need careful interpretation |
| Robust median/MAD | Per-band median-centred absolute z-like score | Highlights local outliers against the spatial majority; broad scene-wide changes may be attenuated |
| Ensemble | Weighted sum of normalized absolute, relative and cosine scores | Combines complementary evidence; weights are explicit and reportable |
| Index | Absolute change in a normalized two-band index | Targeted vegetation, water or built-up screening; band mapping must match the sensor |

**Ensemble normalization:** each component is scaled by its valid-pixel 99th percentile and clipped to [0, 1], then combined using three non-negative weights (absolute, relative, cosine). Default weights are 0.4, 0.3, 0.3.

**Evidence percentile:** each valid pixel receives an empirical rank from 0 to 100 based on its change score. It is a rank within this scene pair, **not a probability, calibrated confidence, or confidence interval**.

### Spectral-index formulas and band mapping

Index mode uses an ordered, one-based pair: **numerator band, denominator band**.

| Index | Formula | Typical band roles |
|---|---|---|
| NDVI | (NIR - Red) / (NIR + Red) | NIR, Red |
| NDWI | (Green - NIR) / (Green + NIR) | Green, NIR |
| MNDWI | (Green - SWIR) / (Green + SWIR) | Green, SWIR |
| NDBI | (SWIR - NIR) / (SWIR + NIR) | SWIR, NIR |

These are index formulas, not sensor presets. SCRANE cannot infer a band wavelength or sensor from a band number. Confirm the required band mapping and reflectance scaling for your sensor/product. Near-zero denominators are assigned index value zero.

### Spatial controls and evidence

- Optional one-band AOI mask; non-zero pixels are included.
- The AOI mask must match the scene dimensions, CRS and affine transform exactly.
- Scene NoData and AOI masks are combined before threshold selection.
- Region diagnostics include area, centroid, bounding box, boundary-pixel count, mean score, 95th-percentile score, maximum score and mean empirical evidence percentile.
- Output includes change mask, source overlay, score map, evidence-rank map, JSON report, and georeferenced GeoTIFF/GeoJSON when metadata permits.
- Physical area is calculated only for projected CRSs with known linear units.

### Radiometric shift audit

Every run records descriptive before/after statistics for each band over the combined valid-pixel mask (including the optional AOI). The report includes valid coverage, before/after means and standard deviations, signed mean and median deltas, mean absolute delta, and the 95th-percentile absolute delta. The workbench presents the same values in a horizontally scrollable audit table. Statistics are computed from the stored pixel samples; SCRANE does not apply sensor-specific scale/offset calibration.

These statistics are diagnostic context, not a pass/fail quality score. They do not prove radiometric calibration, atmospheric correction, sensor harmonization, or scientific comparability. Interpret them alongside acquisition metadata, co-registration, cloud/shadow screening, and sensor-specific processing.

## Input formats and alignment contract

Python engine inputs: GeoTIFF, JP2, other Rasterio-supported rasters, PNG, JPEG, BMP, NPY and NPZ. NPY arrays must be 2D or bands-first 3D. NPZ uses the data array when present, otherwise the first array.

Before/after scenes and optional AOI mask must have matching spatial grids. Scene pairs must also have the same band count. SCRANE intentionally rejects dimension, CRS or transform mismatches and never silently warps images. Co-register, harmonize and mask inputs in a validated upstream workflow before comparing them.

## Quick start

Python 3.10+ is required. C++ builds require CMake 3.20+ and a C++17 compiler.

### Install

~~~bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
~~~

On Linux, Rasterio may need GDAL system libraries if a compatible wheel is unavailable.

### Generate deterministic demo scenes

~~~bash
python scripts/generate_demo.py --output demo
~~~

### Run a standard change analysis

~~~bash
scrane analyze demo/before.tif demo/after.tif --output outputs/demo --threshold-mode otsu --min-area 8 --json
~~~

### Run robust change detection within an AOI

~~~bash
scrane analyze demo/before.tif demo/after.tif --method robust --aoi-mask demo/aoi.tif --threshold-mode quantile --quantile 0.995 --min-area 12 --output outputs/robust
~~~

### Run a sensor-mapped index difference

~~~bash
scrane analyze demo/before.tif demo/after.tif --method index --spectral-index ndvi --index-bands 4,3 --threshold-mode fixed --threshold 0.12 --output outputs/ndvi-change
~~~

### Run the weighted ensemble

~~~bash
scrane analyze demo/before.tif demo/after.tif --method ensemble --ensemble-weights 0.5 0.3 0.2 --threshold-mode otsu --output outputs/ensemble
~~~

### Start the browser workbench

~~~bash
scrane-server
~~~

Open http://127.0.0.1:8000. API documentation is at /docs; operational health is at /api/health.

## CLI options

| Option | Values | Default | Meaning |
|---|---|---:|---|
| --method | absolute, relative, cosine, robust, ensemble, index | absolute | Change-score strategy |
| --spectral-index | ndvi, ndwi, mndwi, ndbi | unset | Formula for index mode |
| --index-bands | numerator,denominator | unset | Ordered one-based band pair |
| --ensemble-weights | three numbers | 0.4 0.3 0.3 | Absolute, relative, cosine weights |
| --aoi-mask | raster path | unset | Optional one-band AOI raster |
| --threshold-mode | otsu, quantile, fixed | otsu | Score cutoff strategy |
| --threshold | finite number >= 0 | unset | Required for fixed threshold |
| --quantile | strictly between 0 and 1 | 0.98 | Quantile cutoff |
| --min-area | integer >= 1 | 4 | Minimum connected region size in pixels |
| --connectivity | 4, 8 | 8 | Neighborhood connectivity |
| --bands | comma-separated one-based numbers | all | Selected bands for non-index metrics |
| --output | directory | outputs/run | Output package directory |

A pixel is initially marked changed when its score is strictly greater than the effective threshold. Connected regions smaller than --min-area are removed after thresholding.

## Output package

- change_mask.png: binary changed-pixel mask.
- change_score.png: relative score-intensity visualization.
- change_overlay.png: detected pixels highlighted on the reference scene preview.
- change_evidence.png: empirical change-score percentile ranks (not probabilities).
- report.json: engine version, inputs, config, counts, area, threshold, region diagnostics, and per-band radiometric diagnostics.
- change_mask.tif: georeferenced change mask with an internal validity mask, when source metadata supports it.
- change_regions.geojson: polygonized changes in the source CRS, when georeferencing is available.

## Configuration and resource limits

Copy .env.example to .env for Docker Compose.

| Variable | Default | Meaning |
|---|---:|---|
| SCRANE_HOST | 127.0.0.1 | Server bind address; Compose sets 0.0.0.0 inside container |
| SCRANE_PORT | 8000 | HTTP port |
| SCRANE_LOG_LEVEL | info | Uvicorn log level |
| SCRANE_MAX_UPLOAD_MB | 100 | Per-file upload byte limit |
| SCRANE_MAX_RASTER_PIXELS | 25000000 | Maximum rows × columns per raster |
| SCRANE_MAX_RASTER_SAMPLES | 50000000 | Maximum bands × rows × columns per raster |
| SCRANE_MAX_RASTER_BANDS | 32 | Maximum bands per raster |

Upload size, pixel count, sample count and band count are independent limits. Lower them for constrained environments. Uploaded files are written to a temporary directory and removed after each request.

## Architecture

~~~text
src/scrane/
  config.py          validated method/threshold/index configuration
  raster_io.py       loading, NoData, resource and grid validation
  detection.py       six scoring methods, thresholds and evidence ranks
  reporting.py       region diagnostics, JSON and GeoJSON
  quality.py         per-band radiometric distribution diagnostics
  visualization.py   masks, overlays, score/evidence maps
  pipeline.py        AOI-aware end-to-end orchestration
  cli.py             scrane command
  api.py             FastAPI endpoints and upload controls
  server.py          local server launcher
  web/               responsive advanced workbench
cpp/                 C++17 PGM reference kernel and tests
tests/               Python unit and integration tests
scripts/             reproducible demo generator
~~~

## Tests and quality checks

~~~bash
python -m pytest --cov=scrane --cov-report=term-missing --cov-fail-under=80
ruff check src tests scripts

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure

node --check src/scrane/web/app.js
~~~

GitHub Actions tests Python 3.10–3.13 and builds/tests the C++17 target on Ubuntu.

## Native PGM reference executable

The separate C++17 reference kernel accepts ASCII P2 and binary P5 grayscale PGM, including 16-bit P5 samples. It uses absolute per-pixel intensity difference and writes a binary P5 mask.

~~~bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/scrane-native before.pgm after.pgm change-mask.pgm 12
ctest --test-dir build --output-on-failure
~~~

Threshold is an integer from zero through the image maximum. Native input is limited to 25 million pixels per image. This kernel is not a replacement for the Python multi-band geospatial engine.

## Docker deployment

Requires Docker Engine and the Compose plugin.

~~~bash
cp .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs -f scrane
docker compose down
~~~

Open http://127.0.0.1:8000. Compose binds to loopback, drops Linux capabilities, uses a read-only root filesystem, enables no-new-privileges, and runs as a non-root user. For remote use, place it behind an authenticated TLS reverse proxy, restrict network ingress, apply resource limits and monitoring, and do not expose the unauthenticated local workbench directly to the public internet.

## Interpretation and limitations

- Robust median/MAD assumes most valid pixels form a background distribution; broad uniform changes may be suppressed.
- Ensemble components are normalized within the current scene pair, so scores are relative to that pair and weights are not calibrated model probabilities.
- Empirical evidence percentiles are ranks, not probabilities.
- Index band roles are not sensor-autodetected. Wrong band mapping can produce scientifically misleading output.
- No algorithm removes the need for co-registration, cloud/shadow screening, radiometric harmonization, seasonal context or expert review.
- The engine does not perform orthorectification, atmospheric correction, image registration, cloud classification, time-series modelling or causal change classification.
- Native PGM support is a limited single-band reference kernel.

## License

No license was present in the original repository. No license has been added or changed. All rights remain with the repository owner unless a license is added separately.
