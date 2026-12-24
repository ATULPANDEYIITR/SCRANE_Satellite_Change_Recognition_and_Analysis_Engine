from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin

def write_geotiff(path: Path, data: np.ndarray, *, transform=None, crs: str | None = "EPSG:32643", nodata: float | None = -9999.0) -> Path:
    if data.ndim == 2:
        data = data[np.newaxis, ...]
    profile = {
        "driver": "GTiff", "height": data.shape[1], "width": data.shape[2],
        "count": data.shape[0], "dtype": data.dtype,
        "transform": transform or from_origin(500000, 4500000, 10, 10), "nodata": nodata,
    }
    if crs is not None:
        profile["crs"] = crs
    with rasterio.open(path, "w", **profile) as dataset:
        dataset.write(data)
    return path
