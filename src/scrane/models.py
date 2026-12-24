"""Internal data structures shared by the raster pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(slots=True)
class RasterData:
    """A raster normalized to bands-first float32 data and a valid-pixel mask."""

    data: np.ndarray
    valid_mask: np.ndarray
    metadata: dict[str, Any]
    source: Path


@dataclass(slots=True)
class DetectionResult:
    """Pixel scores, evidence percentile, thresholded mask, labels and threshold."""

    score: np.ndarray
    evidence_percentile: np.ndarray
    mask: np.ndarray
    labels: np.ndarray
    threshold: float
    component_count: int
