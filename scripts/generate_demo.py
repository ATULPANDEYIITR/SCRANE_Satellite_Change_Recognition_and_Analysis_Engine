"""Generate a deterministic georeferenced raster pair for SCRANE quick-start use."""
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
    base = rng.normal(90, 8, size=(3, rows, cols)).clip(0, 255).astype(np.uint8)
    changed = base.copy()
    changed[:, 70:125, 85:150] = np.clip(changed[:, 70:125, 85:150].astype(np.int16) + 65, 0, 255).astype(np.uint8)
    changed[:, 165:205, 175:225] = np.clip(changed[:, 165:205, 175:225].astype(np.int16) - 45, 0, 255).astype(np.uint8)
    profile = {
        "driver": "GTiff", "height": rows, "width": cols, "count": 3,
        "dtype": "uint8", "crs": "EPSG:32644",
        "transform": from_origin(500000, 3100000, 10, 10), "compress": "deflate",
    }
    for name, array in (("before.tif", base), ("after.tif", changed)):
        with rasterio.open(output / name, "w", **profile) as dataset:
            dataset.write(array)
    print("Created", output / "before.tif", "and", output / "after.tif")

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
