"""Descriptive radiometric comparability diagnostics for aligned scene pairs."""

from __future__ import annotations

from typing import Any

import numpy as np


def summarize_radiometric_diagnostics(
    before: np.ndarray,
    after: np.ndarray,
    valid_mask: np.ndarray,
) -> dict[str, Any]:
    """Summarize per-band distribution shifts over pixels valid in both scenes.

    These statistics describe the supplied samples. They do not establish that
    scenes are radiometrically calibrated, atmospherically corrected, or suitable
    for scientific comparison.
    """
    left = np.asarray(before, dtype=np.float64)
    right = np.asarray(after, dtype=np.float64)
    mask = np.asarray(valid_mask, dtype=bool)
    if left.ndim != 3 or left.shape != right.shape:
        raise ValueError("before and after must have identical (bands, height, width) shapes")
    if left.shape[0] == 0:
        raise ValueError("At least one spectral band is required")
    if mask.shape != left.shape[1:]:
        raise ValueError("valid_mask dimensions do not match the raster")

    # Exclude non-finite samples even when a caller supplies an overly broad mask.
    effective_mask = mask & np.all(np.isfinite(left), axis=0) & np.all(np.isfinite(right), axis=0)
    valid_pixels = int(np.count_nonzero(effective_mask))
    if valid_pixels == 0:
        raise ValueError("No finite valid pixels are available for radiometric diagnostics")

    bands: list[dict[str, float | int]] = []
    for band_index in range(left.shape[0]):
        before_values = left[band_index][effective_mask]
        after_values = right[band_index][effective_mask]
        delta = after_values - before_values
        absolute_delta = np.abs(delta)
        bands.append(
            {
                "band": band_index + 1,
                "before_mean": float(np.mean(before_values)),
                "after_mean": float(np.mean(after_values)),
                "before_std": float(np.std(before_values)),
                "after_std": float(np.std(after_values)),
                "mean_delta": float(np.mean(delta)),
                "median_delta": float(np.median(delta)),
                "mean_absolute_delta": float(np.mean(absolute_delta)),
                "p95_absolute_delta": float(np.percentile(absolute_delta, 95)),
            }
        )

    total_pixels = int(mask.size)
    return {
        "valid_pixels": valid_pixels,
        "total_pixels": total_pixels,
        "valid_coverage_percent": float(valid_pixels / total_pixels * 100.0),
        "bands": bands,
        "interpretation_note": (
            "Descriptive statistics over the combined valid-pixel and AOI mask only. "
            "They do not establish radiometric calibration or sensor comparability."
        ),
    }
