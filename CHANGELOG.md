# Changelog

All notable project changes are recorded here.

## [1.1.0] - 2026-12-24
### Added
- Median/MAD robust scoring to reduce sensitivity to global additive radiometric offsets.
- A weighted ensemble of normalized absolute, relative and cosine metrics.
- NDVI, NDWI, MNDWI and NDBI index-difference detection with explicit numerator/denominator band mapping.
- Optional one-band AOI masks with strict spatial-grid validation.
- Empirical evidence percentile map and per-region mean, P95, maximum score, boundary count and mean evidence rank.
- Raster sample and band-count resource guards.
- Advanced frontend controls and four output preview panels.
- A four-band synthetic scene generator with a matching AOI mask.
- CI check for browser JavaScript syntax.

### Changed
- Report schema and engine version advanced to 1.1.0.
- Reports record the optional AOI mask and expanded region diagnostics.
- The browser submits only fields relevant to the selected metric and omits unselected AOI uploads.

### Interpretation notes
- Evidence percentiles are empirical ranks, not probabilities.
- Index band assignments must be selected for the sensor/product.
- Robust median/MAD scoring assumes the spatial majority represents background and can attenuate broad scene-wide changes.
- Synthetic demo values are illustrative and are not calibrated reflectance.

## [1.0.0] - 2026-12-24
### Added
- Multi-band raster analysis with absolute RMSE, relative difference, and cosine spectral-angle scores.
- Otsu, quantile, and fixed threshold modes and connected-component cleanup.
- NoData-aware GeoTIFF, GeoJSON, PNG preview, and JSON report outputs.
- CLI and local FastAPI browser workbench.
- C++17 grayscale PGM reference detector.
- Python/native tests, GitHub Actions CI, Docker and Compose configuration, and synthetic demo data generation.
