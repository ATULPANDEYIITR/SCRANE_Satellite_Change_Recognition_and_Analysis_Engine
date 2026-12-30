# SCRANE Engineering Plan

## Product scope
SCRANE compares aligned Earth-observation rasters, quantifies pixel-level change, groups detections into regions and generates reviewable evidence. It is a screening and analysis aid, not a semantic classifier or substitute for expert interpretation.

## Version 1.1 definition of done
- [x] Preserve the original baseline and maintain a separate backup branch.
- [x] Implement multi-band raster loading, NoData handling and strict CRS/grid checks.
- [x] Implement six scoring modes: absolute, relative, cosine, robust MAD, weighted ensemble and spectral-index difference.
- [x] Implement Otsu, quantile and fixed thresholds.
- [x] Add AOI mask support with exact grid validation.
- [x] Add empirical evidence ranks and region-level score, boundary and area diagnostics.
- [x] Enforce pixel, sample, band and upload-size limits.
- [x] Expose advanced controls in CLI, API and browser workbench.
- [x] Export change mask, score map, evidence map, overlay and structured report.
- [x] Add/extend automated tests and update documentation.
- [x] Confirm hosted CI across Python 3.10–3.13, C++17 and browser JavaScript.

## Version 1.2 definition of done
- [x] Add per-band before/after radiometric distribution diagnostics.
- [x] Restrict diagnostics to pixels valid in both scenes and inside the optional AOI.
- [x] Include the diagnostics in version 1.2 JSON reports and the browser workbench.
- [x] Add focused numerical, masking, invalid-input, pipeline and API regression tests.
- [ ] Confirm hosted CI for Python 3.10–3.13, Ruff, C++17 and browser JavaScript on the final PR head.

## Prioritized next milestones
1. Scientific validity: sensor-specific band presets with provenance, cloud/QA mask adapters and calibration metadata.
2. Temporal analysis: multi-date series, seasonal baselines, persistence and trend/change-point evidence.
3. Accuracy assessment: labeled reference masks, precision/recall/F1/IoU, stratified sampling and uncertainty reporting.
4. Scale: chunked/windowed raster processing, streaming outputs and task progress for large scenes.
5. Operational deployment: authenticated access, durable run registry and object storage only after an approved deployment environment exists.

## Engineering decisions and caveats
- Input scenes and AOI masks are never auto-resampled by SCRANE.
- Spectral index mode uses user-supplied, one-based numerator/denominator bands; no sensor inference is attempted.
- Robust median/MAD assumes a spatial majority background and can suppress broad uniform changes.
- Ensemble weights are user-configurable and outputs are relative to the current scene pair.
- Evidence percentiles are empirical score ranks, not calibrated probabilities.
- Physical area is emitted only for projected CRSs with known linear units.
- Demo rasters are synthetic and illustrative, not calibrated reflectance or operational imagery.
- Docker execution, external deployment and tagging remain blocked by the current environment/tool access, not by project code.
- No paid service, license change or external imagery dependency is introduced.
