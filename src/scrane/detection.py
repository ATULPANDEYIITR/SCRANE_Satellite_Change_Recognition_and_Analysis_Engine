"""Advanced spectral change scoring, evidence ranking and region detection."""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from .config import DetectionConfig
from .models import DetectionResult


def _validate_inputs(before: np.ndarray, after: np.ndarray, valid_mask: np.ndarray) -> None:
    if before.shape != after.shape or before.ndim != 3:
        raise ValueError("before and after must have identical (bands, height, width) shapes")
    if valid_mask.shape != before.shape[1:]:
        raise ValueError("valid_mask dimensions do not match the raster")
    if before.shape[0] == 0:
        raise ValueError("At least one spectral band is required")


def _normalized_difference(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    denominator = first + second
    return np.divide(
        first - second,
        denominator,
        out=np.zeros_like(first, dtype=np.float32),
        where=np.abs(denominator) > np.finfo(np.float32).eps,
    )


def _robust_score(delta: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """Median/MAD standardized multi-band change score."""
    scores = np.empty(delta.shape, dtype=np.float32)
    epsilon = np.finfo(np.float32).eps
    for band_index in range(delta.shape[0]):
        samples = delta[band_index][valid_mask]
        centre = float(np.median(samples))
        mad = float(np.median(np.abs(samples - centre)))
        scale = max(1.4826 * mad, epsilon)
        scores[band_index] = np.abs((delta[band_index] - centre) / scale)
    return np.sqrt(np.mean(np.square(scores, dtype=np.float32), axis=0))


def _percentile_scale(score: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """Normalize a score component by its valid-pixel 99th percentile."""
    samples = score[valid_mask]
    if samples.size == 0:
        raise ValueError("No valid pixels are available for score normalization")
    scale = float(np.quantile(samples, 0.99))
    if not np.isfinite(scale) or scale <= np.finfo(np.float32).eps:
        return np.zeros(score.shape, dtype=np.float32)
    return np.clip(score / scale, 0.0, 1.0).astype(np.float32)


def calculate_change_score(
    before: np.ndarray,
    after: np.ndarray,
    valid_mask: np.ndarray,
    method: str = "absolute",
    *,
    spectral_index: str | None = None,
    index_bands: tuple[int, int] | None = None,
    ensemble_weights: tuple[float, float, float] = (0.4, 0.3, 0.3),
) -> np.ndarray:
    """Calculate per-pixel spectral change magnitude from bands-first arrays."""
    _validate_inputs(before, after, valid_mask)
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
        score = np.where(
            (norms <= 1e-12) & np.any(np.abs(delta) > 1e-12, axis=0),
            np.pi / 2,
            score,
        )
    elif method == "robust":
        score = _robust_score(delta, valid_mask)
    elif method == "ensemble":
        components = [
            np.sqrt(np.mean(np.square(delta, dtype=np.float32), axis=0)),
        ]
        denominator = np.abs(right) + np.abs(left) + np.finfo(np.float32).eps
        components.append(np.mean(np.abs(delta) / denominator, axis=0))
        dot = np.sum(left * right, axis=0)
        norms = np.sqrt(np.sum(left * left, axis=0)) * np.sqrt(np.sum(right * right, axis=0))
        cosine = np.divide(dot, norms, out=np.ones_like(dot), where=norms > 1e-12)
        angle = np.arccos(np.clip(cosine, -1.0, 1.0))
        angle = np.where(
            (norms <= 1e-12) & np.any(np.abs(delta) > 1e-12, axis=0),
            np.pi / 2,
            angle,
        )
        components.append(angle)
        normalized = [_percentile_scale(component, valid_mask) for component in components]
        weights = np.asarray(ensemble_weights, dtype=np.float64)
        weights = weights / weights.max()
        weights = weights / weights.sum()
        score = sum(float(weight) * component for weight, component in zip(weights, normalized, strict=True))
    elif method == "index":
        if spectral_index not in {"ndvi", "ndwi", "mndwi", "ndbi"}:
            raise ValueError("spectral_index must be ndvi, ndwi, mndwi, or ndbi")
        if index_bands is None or len(index_bands) != 2:
            raise ValueError("index_bands must contain two one-based band numbers")
        first_band, second_band = index_bands
        if min(first_band, second_band) < 1 or max(first_band, second_band) > left.shape[0]:
            raise ValueError("index_bands references a band outside the input raster")
        before_index = _normalized_difference(left[first_band - 1], left[second_band - 1])
        after_index = _normalized_difference(right[first_band - 1], right[second_band - 1])
        score = np.abs(after_index - before_index)
    else:
        raise ValueError("unsupported change metric")

    score = np.nan_to_num(score, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    score[~valid_mask] = 0.0
    return score


def evidence_percentile(score: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """Return empirical score ranks from 0–100; this is not a probability."""
    values = score[valid_mask]
    result = np.zeros(score.shape, dtype=np.float32)
    if values.size == 1:
        result[valid_mask] = 50.0
        return result
    _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    first_rank = np.cumsum(counts) - counts
    average_rank = first_rank + (counts - 1) / 2.0
    result[valid_mask] = (
        average_rank[inverse] / (values.size - 1) * 100.0
    ).astype(np.float32)
    return result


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
        raise ValueError("No valid pixels remain after applying NoData and AOI masks")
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
    """Run spectral scoring, thresholding, evidence ranking and region cleanup."""
    config = config or DetectionConfig()
    if config.method == "index":
        if config.index_bands is not None and max(config.index_bands) > before.shape[0]:
            raise ValueError(f"index_bands references a missing band; raster has {before.shape[0]}")
        selected_before, selected_after = before, after
    else:
        if config.selected_bands is not None and max(config.selected_bands) > before.shape[0]:
            raise ValueError(f"selected_bands references a missing band; raster has {before.shape[0]}")
        if config.selected_bands is not None:
            indices = np.asarray(config.selected_bands, dtype=int) - 1
            selected_before, selected_after = before[indices], after[indices]
        else:
            selected_before, selected_after = before, after

    score = calculate_change_score(
        selected_before,
        selected_after,
        valid_mask,
        config.method,
        spectral_index=config.spectral_index,
        index_bands=config.index_bands,
        ensemble_weights=config.ensemble_weights,
    )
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
        evidence_percentile=evidence_percentile(score, valid_mask),
        mask=mask,
        labels=labels.astype(np.int32, copy=False),
        threshold=threshold,
        component_count=int(component_count),
    )
