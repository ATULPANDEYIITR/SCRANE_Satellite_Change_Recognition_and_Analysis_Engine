# SCRANE Engineering Plan

## Product scope
SCRANE (Satellite Change Recognition and Analysis Engine) compares two already co-registered Earth-observation raster scenes, quantifies spectral change, and creates reviewable geospatial evidence. It is an analysis aid, not a substitute for expert interpretation or field validation.

## Definition of done
- [x] Read and preserve the original repository state.
- [x] Implement raster ingestion, NoData handling, strict spatial alignment checks, and configurable pixel scoring.
- [x] Implement Otsu, quantile, and fixed threshold strategies.
- [x] Filter connected change regions and compute region summaries.
- [x] Export masks, previews, GeoJSON when possible, GeoTIFF when source georeferencing permits, and a machine-readable report.
- [x] Provide a command-line workflow and HTTP API.
- [x] Provide a responsive, keyboard-operable browser workbench.
- [x] Provide a bounded native C++17 reference kernel.
- [x] Add automated Python and native tests.
- [x] Add CI, container configuration, examples, and operational documentation.
- [ ] Run a clean networked clone/build and hosted GitHub Actions workflow.
- [ ] Build and deploy a container to an approved hosting environment.

## Prioritized milestones
1. Core analysis: pixel scoring, thresholding, region labels, geospatial safeguards.
2. Interfaces: CLI, local API, workbench, native PGM reference kernel.
3. Reliability: tests, resource limits, error handling, deterministic exports.
4. Delivery: CI, Docker/Compose, environment template, user documentation.
5. Release readiness: clean-room verification, CI confirmation, tagged release.

## Engineering decisions
- Inputs are never automatically resampled. Dimension, band count, CRS, and affine-transform mismatches fail with an actionable error to avoid false change from misregistration.
- GeoJSON is emitted only when a usable transform and CRS are present. Physical area is reported only where projected CRS units are known.
- The API runs locally by default, has upload and raster-pixel limits, and deletes temporary uploads after each request.
- The C++17 implementation is explicitly a small grayscale PGM reference kernel. The Python pipeline is the geospatial, multi-band implementation.
- No paid service, external imagery service, credential, or new hosting resource is required by the default workflow.
