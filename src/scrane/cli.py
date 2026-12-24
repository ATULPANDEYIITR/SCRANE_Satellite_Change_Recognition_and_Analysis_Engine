"""Command-line interface for reproducible SCRANE analysis."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from .config import DetectionConfig
from .pipeline import analyze_pair


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scrane",
        description="Detect and summarize changes between two aligned satellite rasters.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze", help="analyze a before/after raster pair")
    analyze.add_argument("before", help="earlier/reference raster")
    analyze.add_argument("after", help="later/comparison raster")
    analyze.add_argument("--output", default="outputs/run", help="result directory (default: outputs/run)")
    analyze.add_argument("--method", choices=("absolute", "relative", "cosine", "robust", "ensemble", "index"), default="absolute")
    analyze.add_argument("--spectral-index", choices=("ndvi", "ndwi", "mndwi", "ndbi"), default=None)
    analyze.add_argument("--index-bands", default="", help="ordered one-based band pair for the spectral index")
    analyze.add_argument("--ensemble-weights", nargs=3, type=float, default=(0.4, 0.3, 0.3), metavar=("ABS", "REL", "COS"))
    analyze.add_argument("--aoi-mask", default=None, help="optional one-band raster mask; non-zero pixels are included")
    analyze.add_argument("--threshold-mode", choices=("otsu", "quantile", "fixed"), default="otsu")
    analyze.add_argument("--threshold", type=float, default=None)
    analyze.add_argument("--quantile", type=float, default=0.98)
    analyze.add_argument("--min-area", type=int, default=4, help="minimum connected region size in pixels")
    analyze.add_argument("--connectivity", type=int, choices=(4, 8), default=8)
    analyze.add_argument("--bands", default="", help="comma-separated, one-based band numbers")
    analyze.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        bands = tuple(int(part.strip()) for part in args.bands.split(",") if part.strip()) or None
        index_bands = tuple(int(part.strip()) for part in args.index_bands.split(",") if part.strip()) or None
        if index_bands is not None and len(index_bands) != 2:
            raise ValueError("--index-bands requires exactly two comma-separated band numbers")
        config = DetectionConfig(
            method=args.method,
            threshold_mode=args.threshold_mode,
            threshold=args.threshold,
            quantile=args.quantile,
            min_component_area=args.min_area,
            connectivity=args.connectivity,
            selected_bands=bands,
            spectral_index=args.spectral_index,
            index_bands=index_bands,
            ensemble_weights=tuple(args.ensemble_weights),
        )
        result = analyze_pair(args.before, args.after, args.output, config, args.aoi_mask)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"SCRANE: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result["report"], indent=2))
    else:
        metrics = result["report"]["metrics"]
        print("SCRANE analysis complete")
        print(f"Changed pixels : {metrics['changed_pixels']:,}")
        print(f"Changed area   : {metrics['changed_percent']:.3f}%")
        print(f"Regions        : {metrics['region_count']:,}")
        print(f"Threshold      : {metrics['effective_threshold']:.6g}")
        print(f"Outputs        : {result['output_dir']}")
    return 0
