# SCRANE Progress

Updated: 2026-12-30

## Version 1.1 advanced development completed
- Added six scoring methods: absolute RMSE, relative difference, cosine spectral angle, robust median/MAD, weighted ensemble and spectral-index change (NDVI, NDWI, MNDWI, NDBI).
- Added explicit one-based numerator/denominator band mapping for spectral-index analysis.
- Added optional one-band AOI masks with strict dimension, CRS and affine-transform validation.
- Added empirical 0–100 score ranks and a dedicated evidence map. These are ranks, not probabilities.
- Added per-region mean/P95/maximum score, mean evidence rank, boundary count, centroid, bounding box and physical area when supported.
- Added maximum raster band and total-sample limits alongside pixel and upload limits.
- Extended the CLI, FastAPI API, browser controls and four result previews.
- Added safe handling for unselected AOI uploads and irrelevant disabled form fields.
- Extended automated tests for robust scoring, ensemble normalization edge cases, spectral indices, AOI masking/alignment, evidence ranks, API handling, raster resource limits and the demo generator.
- Updated the synthetic demo generator to create four illustrative bands and a matching AOI raster.
- Added a browser JavaScript syntax job to GitHub Actions.
- Published version 1.1.0 documentation, changelog, plan, resource-limit environment variables and Compose defaults.

## Published commits
- 9429add: feat: add robust spectral scoring and AOI-aware evidence analysis
- 8510876: feat: add advanced analysis workbench and reproducible AOI demo
- 92d0890: docs: publish SCRANE v1.1 advanced workflow and limits
- c3dea81: fix: remove duplicate AOI validator import in tests

## Final hosted verification
- GitHub Actions run 51505100325 completed successfully on commit c3dea813018276f21934b33eccc5d3c72b6615d1.
- All six jobs passed: Python 3.10, Python 3.11, Python 3.12, Python 3.13, native C++17 build/CTest and browser JavaScript syntax.
- Python 3.12 Ruff lint: all checks passed.
- Python 3.12 test suite: 60 passed, 90.72% coverage (required threshold: 80%).
- Python 3.10, 3.11 and 3.13 test jobs also completed successfully.
- The version 1.0 baseline workflow had also passed before the v1.1 work.

## Remaining external constraints
- No production deployment was performed because no approved hosting environment or production credential was configured.
- Docker image/Compose execution was not performed because Docker is unavailable in the working environment.
- No release or backup tag was created because the available connected GitHub actions did not expose tag creation. The backup branch remains available.
- A separate local clean clone following only README instructions was not run. GitHub Actions did perform fresh hosted checkouts and completed package installation, build and tests.
- The working environment cannot resolve GitHub for conventional local git clone/push commands; all branch updates used GitHub API trees/commits and expected-head fast-forward checks.

## Safety and scope
- Original repository state remains preserved in backup-before-agent at 4b03cb444246f1e32fd1af9ef08f2d6041190cb3.
- No secrets were identified in reviewed repository files.
- No force-push, branch deletion, history rewrite, visibility change or license change.
- No paid resource or unapproved production resource was created.

## Next advanced milestones
1. Sensor-aware band presets, QA/cloud-mask adapters and radiometric metadata.
2. Multi-date temporal baselines, trend and persistence analysis.
3. Accuracy assessment with labeled masks and precision/recall/F1/IoU.
4. Windowed/chunked processing for larger raster stacks.
5. Authenticated remote deployment only after an approved environment is available.


## Version 1.2.0 development session
- Added `src/scrane/quality.py` for per-band before/after means, standard deviations, signed mean/median shifts, mean absolute delta and P95 absolute delta.
- Diagnostics use the combined scene-validity and AOI mask, and defensively exclude non-finite samples.
- Integrated diagnostics into pipeline-generated reports and advanced the engine/report schema to 1.2.0.
- Added numerical and invalid-input tests in `tests/test_quality.py`, pipeline assertions, and an API response regression check.
- Added a responsive radiometric audit table and valid-coverage summary to the browser workbench.
- GitHub Actions run 52675088191 completed successfully on source commit 1f10a1048f628edcc411521381d7b810f92d1ff3.
- All six hosted jobs passed: Python 3.10, 3.11, 3.12, 3.13, native C++17 build/CTest, and browser JavaScript syntax.
- Python 3.12 Ruff lint passed; pytest reported 66 passed and 91.03% coverage (80% required). One upstream Starlette/httpx TestClient deprecation warning remains non-blocking.
- A local clone/test run was not possible because the execution environment could not resolve github.com. No local test result is claimed.

## Development commits
- 165b3a4: feat: add per-band radiometric diagnostics to analysis reports
- 056e938: feat: surface radiometric diagnostics in the analysis workbench
- 066ddb1: docs: document SCRANE v1.2 radiometric audit workflow
- 1f10a10: perf: bound memory use in radiometric diagnostics

## Active review boundary
- Draft PR #1: https://github.com/ATULPANDEYIITR/SCRANE_Satellite_Change_Recognition_and_Analysis_Engine/pull/1
- Development branch: `feat/radiometric-diagnostics-v1-2`
