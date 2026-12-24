"""Generate a deterministic four-band georeferenced scene pair and AOI mask."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin


def generate(output: Path, seed: int = 17) -> None:
    output.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    rows, cols = 256, 256
    # Synthetic band order: Blue, Green, Red, NIR. Values are illustrative,
    # not calibrated surface reflectance and not tied to a real sensor.
    means = np.asarray([65, 90, 80, 120], dtype=np.float32)[:, None, None]
    base = rng.normal(means, 5, size=(4, rows, cols)).clip(1, 250).astype(np.float32)
    changed = base.copy()
    changed[:, 70:125, 85:150] += 35
    changed[3, 165:205, 175:225] -= 45
    changed = changed.clip(1, 250).astype(np.float32)
    profile = {
        "driver": "GTiff",
        "height": rows,
        "width": cols,
        "count": 4,
        "dtype": "float32",
        "crs": "EPSG:32644",
        "transform": from_origin(500000, 3100000, 10, 10),
        "compress": "deflate",
    }
    for name, array in (("before.tif", base), ("after.tif", changed)):
        with rasterio.open(output / name, "w", **profile) as dataset:
            dataset.write(array)
    aoi = np.zeros((1, rows, cols), dtype=np.uint8)
    aoi[:, 16:-16, 16:-16] = 1
    aoi_profile = {**profile, "count": 1, "dtype": "uint8", "nodata": 0}
    with rasterio.open(output / "aoi.tif", "w", **aoi_profile) as dataset:
        dataset.write(aoi)
    print("Created before.tif, after.tif, and aoi.tif in", output)
    print("Demo bands are illustrative Blue, Green, Red, NIR values, not calibrated reflectance.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("demo"))
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("--seed must be non-negative")
    generate(args.output, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
