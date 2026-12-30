"""Machine-readable analysis reports and optional geospatial region export."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from rasterio.features import shapes
from scipy import ndimage


def summarize_regions(
    labels: np.ndarray,
    pixel_area_m2: float | None = None,
    score: np.ndarray | None = None,
    evidence_percentile: np.ndarray | None = None,
) -> list[dict[str, Any]]:
    """Summarize connected components and per-region score evidence."""
    count = int(labels.max())
    if count == 0:
        return []
    sizes = np.bincount(labels.ravel(), minlength=count + 1)
    objects = ndimage.find_objects(labels, max_label=count)
    centers = ndimage.center_of_mass(np.ones(labels.shape, dtype=np.uint8), labels, range(1, count + 1))
    regions: list[dict[str, Any]] = []
    for region_id, bounds in enumerate(objects, start=1):
        if bounds is None or sizes[region_id] == 0:
            continue
        rows, columns = bounds
        region: dict[str, Any] = {
            "id": region_id,
            "area_pixels": int(sizes[region_id]),
            "centroid_pixel": {"x": float(centers[region_id - 1][1]), "y": float(centers[region_id - 1][0])},
            "bbox_pixels": {
                "x_min": int(columns.start),
                "y_min": int(rows.start),
                "x_max_exclusive": int(columns.stop),
                "y_max_exclusive": int(rows.stop),
            },
        }
        component = labels[rows, columns] == region_id
        boundary = component & ~ndimage.binary_erosion(
            component, structure=np.ones((3, 3), dtype=bool), border_value=0
        )
        region["boundary_pixels"] = int(np.count_nonzero(boundary))
        if score is not None:
            component_scores = score[rows, columns][component]
            region["mean_score"] = float(np.mean(component_scores))
            region["p95_score"] = float(np.percentile(component_scores, 95))
            region["max_score"] = float(np.max(component_scores))
        if evidence_percentile is not None:
            component_evidence = evidence_percentile[rows, columns][component]
            region["mean_evidence_percentile"] = float(np.mean(component_evidence))
        if pixel_area_m2 is not None:
            region["area_m2"] = float(sizes[region_id] * pixel_area_m2)
            region["area_hectares"] = float(sizes[region_id] * pixel_area_m2 / 10_000)
        regions.append(region)
    regions.sort(key=lambda item: (-item["area_pixels"], item["id"]))
    return regions


def write_report(report: dict[str, Any], output_path: Path) -> None:
    output_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_geojson(mask: np.ndarray, transform: Any, crs: Any, output_path: Path) -> bool:
    """Polygonize the binary mask in the source raster CRS."""
    if crs is None or transform is None or not np.any(mask):
        return False
    features = []
    for geometry, value in shapes(mask.astype(np.uint8), mask=mask, transform=transform):
        if int(value) == 1:
            features.append({
                "type": "Feature",
                "properties": {"class": "change"},
                "geometry": geometry,
            })
    document = {
        "type": "FeatureCollection",
        "name": "SCRANE detected change regions",
        "crs": {"type": "name", "properties": {"name": str(crs)}},
        "features": features,
    }
    write_report(document, output_path)
    return True


def pixel_area_square_metres(crs: Any, transform: Any) -> float | None:
    """Return pixel area in m² only for projected CRS with known linear units."""
    if crs is None or transform is None or not crs.is_projected:
        return None
    try:
        factor = float(crs.linear_units_factor[1])
    except (AttributeError, IndexError, TypeError, ValueError):
        return None
    area_in_units = abs(transform.a * transform.e - transform.b * transform.d)
    return float(area_in_units * factor * factor)


def make_report(
    *,
    before_name: str,
    after_name: str,
    config: dict[str, Any],
    threshold: float,
    valid_pixels: int,
    changed_pixels: int,
    regions: list[dict[str, Any]],
    pixel_area_m2: float | None,
    aoi_mask_name: str | None = None,
    radiometric_diagnostics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    changed_percent = (changed_pixels / valid_pixels * 100.0) if valid_pixels else 0.0
    metrics: dict[str, Any] = {
        "valid_pixels": valid_pixels,
        "changed_pixels": changed_pixels,
        "unchanged_pixels": valid_pixels - changed_pixels,
        "changed_percent": changed_percent,
        "region_count": len(regions),
        "effective_threshold": threshold,
    }
    if pixel_area_m2 is not None:
        metrics["pixel_area_m2"] = pixel_area_m2
        metrics["changed_area_m2"] = changed_pixels * pixel_area_m2
        metrics["changed_area_hectares"] = changed_pixels * pixel_area_m2 / 10_000
    return {
        "schema_version": "1.2",
        "engine": {"name": "SCRANE", "version": "1.2.0"},
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inputs": {"before": before_name, "after": after_name, "aoi_mask": aoi_mask_name},
        "radiometric_diagnostics": radiometric_diagnostics,
        "configuration": config,
        "metrics": metrics,
        "regions": regions,
        "outputs": [
            "change_mask.png",
            "change_score.png",
            "change_overlay.png",
            "change_evidence.png",
            "report.json",
        ],
    }
