# SCRANE
### Satellite Change Recognition and Analysis Engine

SCRANE compares two **already co-registered** Earth-observation rasters, calculates pixel-level spectral change, groups contiguous detections into regions, and exports reproducible evidence for review.

Three entry points are included:
- Python geospatial analysis engine for multi-band rasters.
- FastAPI and browser workbench for local operator analysis.
- C++17 grayscale PGM reference kernel.

> SCRANE detects statistical image differences. It does not identify the cause of a difference, establish legal land-use status, or replace expert review. Registration quality, seasonal variation, illumination, atmospheric effects, sensor differences, and acquisition conditions all affect interpretation.

## Highlights
- GeoTIFF, JP2, common image, NumPy NPY and NPZ input.
- NoData/invalid-pixel handling and strict checks for dimensions, band count, CRS and affine transform.
- Absolute per-pixel RMSE, relative difference, and cosine spectral-angle scores.
- Otsu, quantile, or fixed threshold strategies.
- 4- or 8-connected region grouping and minimum region size.
- PNG change mask, score visualization and change overlay.
- GeoTIFF mask with source georeferencing and internal validity mask when supported.
- GeoJSON polygons when CRS and affine transform are available.
- JSON metrics and component summaries; physical area only when projected CRS units support it.
- CLI, local browser workbench, and bounded C++17 reference executable.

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

### Generate deterministic demo rasters

~~~bash
python scripts/generate_demo.py --output demo
~~~

### Run the analysis CLI

~~~bash
scrane analyze demo/before.tif demo/after.tif --output outputs/demo --threshold-mode otsu --min-area 8 --json
~~~

The output directory contains change_mask.png, change_score.png, change_overlay.png, report.json and, when geospatial metadata is supported, change_mask.tif and change_regions.geojson.

### Start the browser workbench

~~~bash
scrane-server
~~~

Open http://127.0.0.1:8000. Interactive API documentation is at /docs; health is at /api/health.

## Analysis configuration

| Option | Values | Default | Meaning |
|---|---|---:|---|
| --method | absolute, relative, cosine | absolute | Pixel spectral change score |
| --threshold-mode | otsu, quantile, fixed | otsu | Score cutoff strategy |
| --threshold | finite number >= 0 | unset | Required for fixed threshold |
| --quantile | strictly between 0 and 1 | 0.98 | Quantile cutoff |
| --min-area | integer >= 1 | 4 | Minimum connected region size in pixels |
| --connectivity | 4, 8 | 8 | Neighborhood connectivity |
| --bands | one-based comma-separated numbers | all | Example: 1,2,3 |

Absolute is the root-mean-square difference across selected bands in source units. Relative is the mean absolute difference divided by the sum of absolute before/after values. Cosine is the spectral angle in radians.

For fixed thresholding, set threshold-mode to fixed and provide threshold. For quantile cutoff use threshold-mode quantile. A changed pixel must have a score strictly greater than the effective threshold.

### Input alignment contract

Before and after rasters must have identical band count, row count, column count, CRS presence/value, and affine transform. SCRANE intentionally fails rather than silently warping data. Co-register and resample outside SCRANE with an appropriate geospatial workflow, then verify the output grid.

For NPY input, use a 2D array or a bands-first 3D array shaped (bands, rows, columns). NPZ uses the data array when present, otherwise the first array in the archive.

## Output report

report.json records input filenames, configuration, valid/changed/unchanged pixels, changed percentage, effective threshold, connected-region count, pixel area, centroid and pixel bounding box. Physical area fields are only included for projected CRSs with known linear units. Centroids and bounding boxes use pixel coordinates. GeoJSON geometry uses the source raster CRS.

## Configuration

Copy .env.example to .env when using Docker Compose.

| Variable | Default | Meaning |
|---|---|---|
| SCRANE_HOST | 127.0.0.1 | Server bind address; Compose sets 0.0.0.0 inside the container |
| SCRANE_PORT | 8000 | HTTP port |
| SCRANE_LOG_LEVEL | info | Uvicorn log level |
| SCRANE_MAX_UPLOAD_MB | 100 | Maximum size of each uploaded file |
| SCRANE_MAX_RASTER_PIXELS | 25000000 | Maximum rows × columns per input |

Upload-byte and raster-pixel limits are independent. Reduce both for constrained environments. Uploaded files are held in a temporary directory and removed after each request.

## Architecture

~~~text
src/scrane/
  config.py          validated analysis configuration
  raster_io.py       raster loading, NoData and alignment checks
  detection.py       spectral scores, thresholds and connected components
  reporting.py       metrics, region summaries and GeoJSON
  visualization.py   PNG masks, overlays and score maps
  pipeline.py        end-to-end orchestration
  cli.py             scrane command
  api.py             FastAPI endpoints
  server.py          local server launcher
  web/               responsive browser workbench
cpp/
  include/           native public header
  src/               C++17 reference kernel
  tests/             native tests
tests/               Python tests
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

GitHub Actions runs Python tests on Python 3.10–3.13 and builds/tests the C++17 target on Ubuntu. Ruff runs on Python 3.12.

## Native PGM reference executable

The separate C++17 reference kernel accepts ASCII P2 and binary P5 grayscale PGM files, including 16-bit P5 samples. It compares absolute per-pixel intensity differences and writes a binary P5 mask.

~~~bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/scrane-native demo-before.pgm demo-after.pgm change-mask.pgm 12
ctest --test-dir build --output-on-failure
~~~

The optional threshold is an integer from zero through the image maximum value. The native input limit is 25 million pixels per image. This compact kernel is intentionally not a replacement for the Python multi-band geospatial engine.

## Docker deployment

Requires Docker Engine and the Compose plugin.

~~~bash
cp .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs -f scrane
docker compose down
~~~

Open http://127.0.0.1:8000. The Compose service binds to loopback, drops Linux capabilities, uses a read-only root filesystem, enables no-new-privileges, and runs as a non-root user. For remote deployment, place it behind an authenticated TLS reverse proxy, restrict network ingress, apply resource limits, and establish monitoring before use. Do not expose the unauthenticated workbench directly to the public internet.

## Troubleshooting

- **CRS, transform or dimension mismatch:** co-register inputs explicitly; inspect their grids and metadata first.
- **No valid pixels:** inspect NoData masks and valid overlap in both scenes.
- **No detections:** inspect the score map, method and threshold; a high cutoff can legitimately produce an empty mask.
- **Unexpectedly large detections:** check registration, seasonal effects, cloud/shadow masking, calibration and acquisition conditions.
- **GeoTIFF/GeoJSON not emitted:** exports require geospatial CRS and affine-transform metadata.
- **Area not reported:** physical area is omitted for geographic or unknown units.
- **Upload rejected:** check extension, per-file upload limit and raster-pixel limit.
- **Rasterio/GDAL errors:** use a compatible Python wheel or install matching GDAL runtime libraries.

## Scope and limitations

The Python pipeline is a general-purpose spectral baseline, not a trained semantic segmentation model. It does not perform orthorectification, cloud masking, atmospheric correction, image registration, sensor harmonization, terrain correction, time-series analysis or causal classification. Those steps belong in a validated upstream workflow where relevant. The native C++ target is a compact single-band PGM kernel, not a second implementation of the geospatial pipeline.

## License

No license was present in the original repository. No license has been added or changed. All rights remain with the repository owner unless a license is added separately.
