# SCRANE Progress

Updated: 2026-12-24

## Version 1.1 advanced development
- Published backend commit 9429add: six scoring modes (absolute RMSE, relative difference, cosine spectral angle, robust median/MAD, weighted ensemble and index change), strict one-based index band mapping, AOI processing, empirical evidence ranks, expanded region statistics, raster sample/band limits, API/CLI updates and extended tests.
- Published frontend/demo commit 8510876: advanced method controls, index mapping, ensemble weights, optional AOI upload, four analytical previews, region diagnostics, four-band synthetic scenes with a matching AOI raster, demo-generation tests and a Node syntax-check CI job.
- Updated the browser to disable irrelevant form controls and omit empty AOI uploads.
- Added regression coverage for very large finite ensemble weights and one-pixel evidence ranking.
- Version 1.1 source and test blobs were fetched back for content verification before commit creation.
- Version 1.0 hosted GitHub Actions run 51502333102 completed successfully across Python 3.10–3.13 and native C++17.

## Current verification and delivery
- Version 1.1 changes are pushed to main in two fast-forward commits; final documentation/configuration update is being prepared.
- The new version 1.1 hosted workflow result has not yet been observed; its test status is pending.
- No live deployment: no approved deployment provider or production credential is configured.
- No conventional clean clone: the execution environment cannot resolve GitHub for normal git network operations; GitHub API writes use expected-head fast-forward checks.

## Pending
- Publish v1.1 README, changelog, plan, environment and Compose resource-limit defaults.
- Confirm GitHub Actions across Python 3.10–3.13, C++17 and browser JavaScript.
- Resolve hosted test/lint failures without reducing test strength.
- Future work may address sensor presets, QA/cloud adapters, temporal analysis, accuracy assessment and chunked large-raster processing.

## Safety and scope
- No secrets found in reviewed repository content.
- No force-push, branch deletion, history rewrite, visibility or license change.
- No paid resource or unapproved production deployment created.
