"""Validated configuration for SCRANE change-detection runs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

Method = Literal["absolute", "relative", "cosine", "robust", "ensemble", "index"]
ThresholdMode = Literal["otsu", "quantile", "fixed"]
SpectralIndex = Literal["ndvi", "ndwi", "mndwi", "ndbi"]


@dataclass(frozen=True, slots=True)
class DetectionConfig:
    """Controls spectral scoring, thresholding, and region cleanup.

    Band numbers are one-based. Index-band order follows the selected index
    formula (for example, NDVI uses NIR then red).
    """

    method: Method = "absolute"
    threshold_mode: ThresholdMode = "otsu"
    threshold: float | None = None
    quantile: float = 0.98
    min_component_area: int = 4
    connectivity: int = 8
    selected_bands: tuple[int, ...] | None = None
    spectral_index: SpectralIndex | None = None
    index_bands: tuple[int, int] | None = None
    ensemble_weights: tuple[float, float, float] = (0.4, 0.3, 0.3)

    def __post_init__(self) -> None:
        if self.method not in {"absolute", "relative", "cosine", "robust", "ensemble", "index"}:
            raise ValueError("method must be absolute, relative, cosine, robust, ensemble, or index")
        if self.threshold_mode not in {"otsu", "quantile", "fixed"}:
            raise ValueError("threshold_mode must be otsu, quantile, or fixed")
        if self.threshold_mode == "fixed" and self.threshold is None:
            raise ValueError("threshold is required when threshold_mode is fixed")
        if self.threshold is not None and (not math.isfinite(self.threshold) or self.threshold < 0):
            raise ValueError("threshold must be finite and non-negative")
        if not math.isfinite(self.quantile) or not 0.0 < self.quantile < 1.0:
            raise ValueError("quantile must be finite and greater than 0 and less than 1")
        if self.min_component_area < 1:
            raise ValueError("min_component_area must be at least 1")
        if self.connectivity not in {4, 8}:
            raise ValueError("connectivity must be 4 or 8")
        if self.selected_bands is not None:
            if not self.selected_bands or any(band < 1 for band in self.selected_bands):
                raise ValueError("selected_bands must contain positive, one-based band numbers")
            if len(set(self.selected_bands)) != len(self.selected_bands):
                raise ValueError("selected_bands cannot contain duplicates")
        if self.method == "index":
            if self.spectral_index not in {"ndvi", "ndwi", "mndwi", "ndbi"}:
                raise ValueError("index method requires spectral_index: ndvi, ndwi, mndwi, or ndbi")
            if self.index_bands is None or len(self.index_bands) != 2:
                raise ValueError("index method requires index_bands with two one-based band numbers")
            if any(band < 1 for band in self.index_bands) or self.index_bands[0] == self.index_bands[1]:
                raise ValueError("index_bands must contain two distinct positive band numbers")
            if self.selected_bands is not None:
                raise ValueError("selected_bands cannot be combined with index mode; use index_bands")
        elif self.spectral_index is not None or self.index_bands is not None:
            raise ValueError("spectral_index and index_bands are only valid with method='index'")
        if len(self.ensemble_weights) != 3:
            raise ValueError("ensemble_weights must contain absolute, relative, and cosine weights")
        if any(not math.isfinite(weight) or weight < 0 for weight in self.ensemble_weights):
            raise ValueError("ensemble weights must be finite and non-negative")
        if sum(self.ensemble_weights) <= 0:
            raise ValueError("at least one ensemble weight must be greater than zero")
