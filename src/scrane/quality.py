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
    for scientific comparison. Scene arrays are not widened wholesale: samples
    are extracted and summarized one band at a time to bound additional memory.
    """
    left = np.asarray(before)
    right = np.asarray(after)
    mask = np.asarray(valid_mask, dtype=bool)
    if left.ndim != 3 or left.shape != right.shape:
        raise ValueError("before and after must have identical (bands, height, width) shapes")
    if left.shape[0] == 0:
        raise ValueError("At least one spectral band is required")
    if mask.shape != left.shape[1:]:
        raise ValueError("valid_mask dimensions do not match the raster")

    effective_mask = mask.copy()
    for band_index in range(left.shape[0]):
        effective_mask &= np.isfinite(left[band_index]) & np.isfinite(right[band_index])
    valid_pixels = int(np.count_nonzero(effective_mask))
    if valid_pixels == 0:
        raise ValueError("No finite valid pixels are available for radiometric diagnostics")

    sample_dtype = np.result_type(left.dtype, right.dtype, np.float32)
    bands: list[dict[str, float | int]] = []
    for band_index in range(left.shape[0]):
        before_values = np.asarray(left[band_index][effective_mask], dtype=sample_dtype)
        after_values = np.asarray(right[band_index][effective_mask], dtype=sample_dtype)
        delta = np.subtract(after_values, before_values)

        mean_delta = float(np.mean(delta, dtype=np.float64))
        # The remaining statistics can safely reuse the per-band delta buffer.
        median_delta = float(np.median(delta, overwrite_input=True))
        np.abs(delta, out=delta)
        mean_absolute_delta = float(np.mean(delta, dtype=np.float64))
        p95_absolute_delta = float(np.percentile(delta, 95, overwrite_input=True))

        bands.append(
            {
                "band": band_index + 1,
                "before_mean": float(np.mean(before_values, dtype=np.float64)),
                "after_mean": float(np.mean(after_values, dtype=np.float64)),
                "before_std": float(np.std(before_values, dtype=np.float64)),
                "after_std": float(np.std(after_values, dtype=np.float64)),
                "mean_delta": mean_delta,
                "median_delta": median_delta,
                "mean_absolute_delta": mean_absolute_delta,
                "p95_absolute_delta": p95_absolute_delta,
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
