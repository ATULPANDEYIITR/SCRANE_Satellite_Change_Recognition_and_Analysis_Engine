"""Validated configuration for SCRANE change-detection runs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

Method = Literal["absolute", "relative", "cosine"]
ThresholdMode = Literal["otsu", "quantile", "fixed"]


@dataclass(frozen=True, slots=True)
class DetectionConfig:
    """Controls spectral scoring, thresholding, and region cleanup.

    ``selected_bands`` uses one-based raster band numbers. ``None`` selects all bands.
    The absolute score is the per-pixel root-mean-square band difference in source units.
    """

    method: Method = "absolute"
    threshold_mode: ThresholdMode = "otsu"
    threshold: float | None = None
    quantile: float = 0.98
    min_component_area: int = 4
    connectivity: int = 8
    selected_bands: tuple[int, ...] | None = None

    def __post_init__(self) -> None:
        if self.method not in {"absolute", "relative", "cosine"}:
            raise ValueError("method must be absolute, relative, or cosine")
        if self.threshold_mode not in {"otsu", "quantile", "fixed"}:
            raise ValueError("threshold_mode must be otsu, quantile, or fixed")
        if self.threshold_mode == "fixed" and self.threshold is None:
            raise ValueError("threshold is required when threshold_mode is fixed")
        if self.threshold is not None and (not math.isfinite(self.threshold) or self.threshold < 0):
            raise ValueError("threshold must be finite and non-negative")
        if not 0.0 < self.quantile < 1.0:
            raise ValueError("quantile must be greater than 0 and less than 1")
        if self.min_component_area < 1:
            raise ValueError("min_component_area must be at least 1")
        if self.connectivity not in {4, 8}:
            raise ValueError("connectivity must be 4 or 8")
        if self.selected_bands is not None:
            if not self.selected_bands or any(band < 1 for band in self.selected_bands):
                raise ValueError("selected_bands must contain positive, one-based band numbers")
            if len(set(self.selected_bands)) != len(self.selected_bands):
                raise ValueError("selected_bands cannot contain duplicates")
