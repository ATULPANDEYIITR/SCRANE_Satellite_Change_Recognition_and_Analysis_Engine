"""End-to-end before/after raster analysis orchestration."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

from .config import DetectionConfig
from .detection import detect_changes
from .raster_io import load_raster, validate_alignment, validate_aoi_alignment, write_geotiff_mask
from .reporting import make_report, pixel_area_square_metres, summarize_regions, write_geojson, write_report
from .quality import summarize_radiometric_diagnostics
from .visualization import save_evidence_map, save_mask, save_overlay, save_score_map


def analyze_pair(
    before_path: str | Path,
    after_path: str | Path,
    output_dir: str | Path,
    config: DetectionConfig | None = None,
    aoi_mask_path: str | Path | None = None,
) -> dict[str, Any]:
    """Analyze two aligned raster inputs and persist a complete result package."""
    config = config or DetectionConfig()
    before = load_raster(before_path)
    after = load_raster(after_path)
    validate_alignment(before, after)
    band_count = before.data.shape[0]
    if config.selected_bands is not None and max(config.selected_bands) > band_count:
        raise ValueError(f"selected_bands references a missing band; raster has {band_count}")

    valid = before.valid_mask & after.valid_mask
    aoi_name: str | None = None
    if aoi_mask_path is not None:
        aoi = load_raster(aoi_mask_path)
        validate_aoi_alignment(before, aoi)
        valid &= aoi.valid_mask & (aoi.data[0] > 0)
        aoi_name = aoi.source.name
    if not np.any(valid):
        raise ValueError("The input pair contains no pixels valid in both rasters")
    radiometric_diagnostics = summarize_radiometric_diagnostics(before.data, after.data, valid)
    detection = detect_changes(before.data, after.data, valid, config)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    mask_path = output / "change_mask.png"
    score_path = output / "change_score.png"
    overlay_path = output / "change_overlay.png"
    evidence_path = output / "change_evidence.png"
    report_path = output / "report.json"
    save_mask(detection.mask, mask_path)
    save_score_map(detection.score, valid, score_path)
    save_overlay(before.data, valid, detection.mask, overlay_path)
    save_evidence_map(detection.evidence_percentile, valid, evidence_path)

    pixel_area = pixel_area_square_metres(before.metadata.get("crs"), before.metadata.get("transform"))
    regions = summarize_regions(detection.labels, pixel_area, detection.score, detection.evidence_percentile)
    report = make_report(
        before_name=before.source.name,
        after_name=after.source.name,
        config=asdict(config),
        threshold=detection.threshold,
        valid_pixels=int(np.count_nonzero(valid)),
        changed_pixels=int(np.count_nonzero(detection.mask)),
        regions=regions,
        pixel_area_m2=pixel_area,
        aoi_mask_name=aoi_name,
        radiometric_diagnostics=radiometric_diagnostics,
    )
    write_report(report, report_path)

    outputs = [mask_path, score_path, overlay_path, evidence_path, report_path]
    if write_geotiff_mask(detection.mask, valid, before.metadata, output / "change_mask.tif"):
        outputs.append(output / "change_mask.tif")
    if write_geojson(
        detection.mask,
        before.metadata.get("transform"),
        before.metadata.get("crs"),
        output / "change_regions.geojson",
    ):
        outputs.append(output / "change_regions.geojson")

    report["outputs"] = [path.name for path in outputs]
    write_report(report, report_path)
    return {
        "report": report,
        "output_dir": str(output),
        "outputs": [str(path) for path in outputs],
        "images": {
            "mask": str(mask_path),
            "score": str(score_path),
            "overlay": str(overlay_path),
            "evidence": str(evidence_path),
        },
    }
