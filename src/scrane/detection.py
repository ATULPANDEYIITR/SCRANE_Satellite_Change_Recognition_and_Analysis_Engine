"""Spectral change scoring, automatic thresholding, and connected-region filtering."""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from .config import DetectionConfig
from .models import DetectionResult


def calculate_change_score(
    before: np.ndarray,
    after: np.ndarray,
    valid_mask: np.ndarray,
    method: str = "absolute",
) -> np.ndarray:
    """Calculate per-pixel change magnitude from bands-first raster arrays."""
    if before.shape != after.shape or before.ndim != 3:
        raise ValueError("before and after must have identical (bands, height, width) shapes")
    if valid_mask.shape != before.shape[1:]:
        raise ValueError("valid_mask dimensions do not match the raster")
    left = np.asarray(before, dtype=np.float32)
    right = np.asarray(after, dtype=np.float32)
    delta = right - left

    if method == "absolute":
        score = np.sqrt(np.mean(np.square(delta, dtype=np.float32), axis=0))
    elif method == "relative":
        denominator = np.abs(right) + np.abs(left) + np.finfo(np.float32).eps
        score = np.mean(np.abs(delta) / denominator, axis=0)
    elif method == "cosine":
        dot = np.sum(left * right, axis=0)
        norms = np.sqrt(np.sum(left * left, axis=0)) * np.sqrt(np.sum(right * right, axis=0))
        cosine = np.divide(dot, norms, out=np.ones_like(dot), where=norms > 1e-12)
        score = np.arccos(np.clip(cosine, -1.0, 1.0))
        score = np.where((norms <= 1e-12) & np.any(np.abs(delta) > 1e-12, axis=0), np.pi / 2, score)
    else:
        raise ValueError("method must be absolute, relative, or cosine")

    score = np.nan_to_num(score, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    score[~valid_mask] = 0.0
    return score



def otsu_threshold(values: np.ndarray, bins: int = 256) -> float:
    """Compute an Otsu threshold for a finite one-dimensional sample."""
    sample = np.asarray(values, dtype=np.float64)
    sample = sample[np.isfinite(sample)]
    if sample.size == 0:
        raise ValueError("Cannot calculate a threshold without valid pixels")
    minimum = float(sample.min())
    maximum = float(sample.max())
    if np.isclose(minimum, maximum):
        return maximum
    histogram, edges = np.histogram(sample, bins=bins, range=(minimum, maximum))
    probabilities = histogram.astype(np.float64)
    probabilities /= probabilities.sum()
    centers = (edges[:-1] + edges[1:]) / 2
    cumulative_probability = np.cumsum(probabilities)
    cumulative_mean = np.cumsum(probabilities * centers)
    total_mean = cumulative_mean[-1]
    denominator = cumulative_probability * (1.0 - cumulative_probability)
    between = np.zeros_like(denominator)
    valid = denominator > 0
    between[valid] = (
        (total_mean * cumulative_probability[valid] - cumulative_mean[valid]) ** 2
        / denominator[valid]
    )
    return float(centers[int(np.argmax(between))])


def resolve_threshold(score: np.ndarray, valid_mask: np.ndarray, config: DetectionConfig) -> float:
    values = score[valid_mask]
    if values.size == 0:
        raise ValueError("No valid pixels remain after applying NoData masks")
    if config.threshold_mode == "fixed":
        assert config.threshold is not None
        return float(config.threshold)
    if config.threshold_mode == "quantile":
        return float(np.quantile(values, config.quantile))
    return otsu_threshold(values)


def detect_changes(
    before: np.ndarray,
    after: np.ndarray,
    valid_mask: np.ndarray,
    config: DetectionConfig | None = None,
) -> DetectionResult:
    """Run the complete pixel-level detection stage."""
    config = config or DetectionConfig()
    if config.selected_bands is not None:
        if max(config.selected_bands) > before.shape[0]:
            raise ValueError(f"selected_bands references a missing band; raster has {before.shape[0]}")
        indices = np.asarray(config.selected_bands, dtype=int) - 1
        before = before[indices]
        after = after[indices]
    score = calculate_change_score(before, after, valid_mask, config.method)
    threshold = resolve_threshold(score, valid_mask, config)
    raw_mask = (score > threshold) & valid_mask

    structure = ndimage.generate_binary_structure(2, 2 if config.connectivity == 8 else 1)
    labels, component_count = ndimage.label(raw_mask, structure=structure)
    if component_count:
        sizes = np.bincount(labels.ravel())
        keep = sizes >= config.min_component_area
        keep[0] = False
        filtered = keep[labels]
        labels, component_count = ndimage.label(filtered, structure=structure)
        mask = labels > 0
    else:
        mask = np.zeros_like(raw_mask, dtype=bool)
        labels = np.zeros(raw_mask.shape, dtype=np.int32)
    return DetectionResult(
        score=score,
        mask=mask,
        labels=labels.astype(np.int32, copy=False),
        threshold=threshold,
        component_count=int(component_count),
    )
