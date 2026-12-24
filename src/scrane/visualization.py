"""Lightweight raster previews that do not depend on a plotting framework."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image


def _stretch_band(band: np.ndarray, valid: np.ndarray) -> np.ndarray:
    samples = band[valid]
    if samples.size == 0:
        return np.zeros(band.shape, dtype=np.uint8)
    low, high = np.percentile(samples, [2, 98])
    if not np.isfinite(low) or not np.isfinite(high) or high <= low:
        return np.zeros(band.shape, dtype=np.uint8)
    stretched = (np.clip(band, low, high) - low) / (high - low)
    return np.clip(stretched * 255, 0, 255).astype(np.uint8)


def to_rgb(data: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """Render one-, two-, or multi-band data as an 8-bit RGB preview."""
    if data.shape[0] == 1:
        channels = [data[0], data[0], data[0]]
    elif data.shape[0] == 2:
        channels = [data[0], data[1], data[0]]
    else:
        channels = [data[0], data[1], data[2]]
    rgb = np.stack([_stretch_band(channel, valid_mask) for channel in channels], axis=-1)
    rgb[~valid_mask] = 0
    return rgb


def save_overlay(data: np.ndarray, valid_mask: np.ndarray, mask: np.ndarray, path: Path) -> None:
    """Save a source preview with detected pixels highlighted in coral red."""
    rgb = to_rgb(data, valid_mask).astype(np.float32)
    highlight = np.asarray([255.0, 75.0, 95.0], dtype=np.float32)
    rgb[mask] = rgb[mask] * 0.38 + highlight * 0.62
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(path)


def save_score_map(score: np.ndarray, valid_mask: np.ndarray, path: Path) -> None:
    """Save a perceptually ordered, blue-to-yellow score visualization."""
    values = score[valid_mask]
    normalized = np.zeros(score.shape, dtype=np.float32)
    if values.size:
        low, high = np.percentile(values, [1, 99])
        if high > low:
            normalized = np.clip((score - low) / (high - low), 0, 1)
    stops = np.asarray(
        [[11, 28, 52], [28, 91, 132], [39, 168, 164], [242, 191, 74]], dtype=np.float32
    )
    scaled = normalized * (len(stops) - 1)
    lower = np.floor(scaled).astype(int)
    upper = np.minimum(lower + 1, len(stops) - 1)
    fraction = (scaled - lower)[..., None]
    rgb = stops[lower] * (1 - fraction) + stops[upper] * fraction
    rgb[~valid_mask] = 0
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(path)


def save_mask(mask: np.ndarray, path: Path) -> None:
    Image.fromarray(mask.astype(np.uint8) * 255, mode="L").save(path)


def save_evidence_map(percentile: np.ndarray, valid_mask: np.ndarray, path: Path) -> None:
    """Save empirical change-score percentile ranks, explicitly not probabilities."""
    normalized = np.clip(percentile / 100.0, 0.0, 1.0)
    stops = np.asarray(
        [[12, 30, 52], [24, 91, 133], [38, 166, 164], [244, 190, 76], [255, 91, 101]],
        dtype=np.float32,
    )
    scaled = normalized * (len(stops) - 1)
    lower = np.floor(scaled).astype(int)
    upper = np.minimum(lower + 1, len(stops) - 1)
    fraction = (scaled - lower)[..., None]
    rgb = stops[lower] * (1.0 - fraction) + stops[upper] * fraction
    rgb[~valid_mask] = 0
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(path)
