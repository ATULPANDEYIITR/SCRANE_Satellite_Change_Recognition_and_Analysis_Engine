"""Raster loading, alignment checks, resource limits and geospatial mask export."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from PIL import Image, UnidentifiedImageError

from .models import RasterData

MAX_RASTER_PIXELS = max(1, int(os.getenv("SCRANE_MAX_RASTER_PIXELS", "25000000")))
MAX_RASTER_SAMPLES = max(1, int(os.getenv("SCRANE_MAX_RASTER_SAMPLES", "50000000")))
MAX_RASTER_BANDS = max(1, int(os.getenv("SCRANE_MAX_RASTER_BANDS", "32")))
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".jp2", ".img"}


def _to_bands_first(array: np.ndarray, *, channels_last: bool = False) -> np.ndarray:
    array = np.asarray(array)
    if array.ndim == 2:
        return array[np.newaxis, ...]
    if array.ndim != 3:
        raise ValueError("Raster data must be a 2D image or a 3D multi-band array")
    if channels_last:
        if array.shape[-1] > 32:
            raise ValueError("Image has too many channels to infer a band axis")
        return np.moveaxis(array, -1, 0)
    # Use a stable axis-inference limit, then enforce the configured band limit
    # after orientation is known. This keeps custom limits below 32 meaningful.
    if array.shape[0] <= 32 and array.shape[-1] <= 32:
        return array
    if array.shape[0] <= 32:
        return array
    if array.shape[-1] <= 32:
        return np.moveaxis(array, -1, 0)
    raise ValueError("Unable to infer the band axis; provide a bands-first array")


def load_raster(path: str | Path) -> RasterData:
    """Load GeoTIFF/JP2, common images, or NumPy arrays without silently resampling."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Raster does not exist: {source}")
    suffix = source.suffix.lower()

    if suffix in {".npy", ".npz"}:
        if suffix == ".npy":
            array = np.load(source, allow_pickle=False, mmap_mode="r")
        else:
            with np.load(source, allow_pickle=False) as archive:
                if not archive.files:
                    raise ValueError("NPZ archive contains no arrays")
                key = "data" if "data" in archive.files else archive.files[0]
                array = archive[key]
        if array.ndim < 2:
            raise ValueError("Raster arrays must have at least two dimensions")
        if array.ndim > 3:
            raise ValueError("Raster arrays must be 2D or 3D bands-first arrays")
        if array.shape[-2] * array.shape[-1] > MAX_RASTER_PIXELS:
            raise ValueError(f"Raster exceeds the configured {MAX_RASTER_PIXELS:,}-pixel limit")
        data = _to_bands_first(np.asarray(array))
        if data.shape[0] > MAX_RASTER_BANDS:
            raise ValueError(f"Raster exceeds the configured {MAX_RASTER_BANDS}-band limit")
        if data.size > MAX_RASTER_SAMPLES:
            raise ValueError(f"Raster exceeds the configured {MAX_RASTER_SAMPLES:,}-sample memory limit")
        valid = np.all(np.isfinite(data), axis=0)
        return RasterData(
            data=np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32),
            valid_mask=valid,
            metadata={"driver": "NumPy", "crs": None, "transform": None, "nodata": None},
            source=source,
        )

    if suffix in _IMAGE_SUFFIXES and suffix not in {".tif", ".tiff", ".jp2", ".img"}:
        try:
            with Image.open(source) as image:
                if image.width * image.height > MAX_RASTER_PIXELS:
                    raise ValueError(f"Raster exceeds the configured {MAX_RASTER_PIXELS:,}-pixel limit")
                if image.mode not in {"1", "L", "I", "F", "RGB", "RGBA", "I;16"}:
                    image = image.convert("RGB")
                image.load()
                is_rgba = image.mode == "RGBA"
                array = np.asarray(image)
            alpha_valid = np.ones(array.shape[:2], dtype=bool)
            if array.ndim == 3 and array.shape[-1] == 4 and is_rgba:
                alpha_valid = array[..., 3] > 0
                array = array[..., :3]
            data = _to_bands_first(array, channels_last=array.ndim == 3)
            if data.shape[0] > MAX_RASTER_BANDS:
                raise ValueError(f"Raster exceeds the configured {MAX_RASTER_BANDS}-band limit")
            if data.size > MAX_RASTER_SAMPLES:
                raise ValueError(f"Raster exceeds the configured {MAX_RASTER_SAMPLES:,}-sample memory limit")
            valid = alpha_valid & np.all(np.isfinite(data), axis=0)
            return RasterData(
                data=np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32),
                valid_mask=valid,
                metadata={"driver": "PIL", "crs": None, "transform": None, "nodata": None},
                source=source,
            )
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError(f"Could not read image file: {source.name}") from exc

    try:
        with rasterio.open(source) as dataset:
            if dataset.width * dataset.height > MAX_RASTER_PIXELS:
                raise ValueError(f"Raster exceeds the configured {MAX_RASTER_PIXELS:,}-pixel limit")
            if dataset.count < 1 or dataset.count > MAX_RASTER_BANDS:
                raise ValueError(f"Raster band count must be between 1 and {MAX_RASTER_BANDS}")
            if dataset.width * dataset.height * dataset.count > MAX_RASTER_SAMPLES:
                raise ValueError(f"Raster exceeds the configured {MAX_RASTER_SAMPLES:,}-sample memory limit")
            masked = dataset.read(masked=True)
            data = np.asarray(masked.filled(0), dtype=np.float32)
            valid = ~np.any(np.ma.getmaskarray(masked), axis=0)
            valid &= np.all(np.isfinite(data), axis=0)
            metadata: dict[str, Any] = {
                "driver": dataset.driver,
                "crs": dataset.crs,
                "transform": dataset.transform,
                "nodata": dataset.nodata,
                "width": dataset.width,
                "height": dataset.height,
                "count": dataset.count,
                "bounds": tuple(dataset.bounds),
                "dtype": dataset.dtypes[0] if dataset.count else None,
            }
    except rasterio.errors.RasterioIOError as exc:
        raise ValueError(f"Unsupported or unreadable raster: {source.name}") from exc

    if data.ndim != 3 or data.shape[0] == 0:
        raise ValueError("Raster contains no readable bands")
    return RasterData(
        data=np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0),
        valid_mask=valid,
        metadata=metadata,
        source=source,
    )


def validate_alignment(before: RasterData, after: RasterData) -> None:
    """Reject dimension, band-count, CRS, or transform mismatches.

    SCRANE intentionally does not auto-resample input rasters: implicit warping can hide
    registration errors and create false change. Align inputs explicitly before analysis.
    """
    if before.data.shape != after.data.shape:
        raise ValueError(
            "Before and after rasters must have identical band, height, and width; "
            f"received {before.data.shape} and {after.data.shape}. Align/resample them first."
        )
    before_crs = before.metadata.get("crs")
    after_crs = after.metadata.get("crs")
    before_transform = before.metadata.get("transform")
    after_transform = after.metadata.get("transform")
    if (before_crs is None) != (after_crs is None):
        raise ValueError("Both rasters must either define a CRS or omit geospatial metadata")
    if before_crs is not None and before_crs != after_crs:
        raise ValueError(f"CRS mismatch: {before_crs} does not match {after_crs}")
    if (before_transform is None) != (after_transform is None):
        raise ValueError("Both rasters must either define an affine transform or omit it")
    if before_transform is not None:
        left = tuple(before_transform)[:6]
        right = tuple(after_transform)[:6]
        if not np.allclose(left, right, rtol=1e-9, atol=1e-8):
            raise ValueError("Raster geotransforms differ; co-register and align inputs first")


def write_geotiff_mask(
    mask: np.ndarray, valid_mask: np.ndarray, metadata: dict[str, Any], output_path: Path
) -> bool:
    """Write a georeferenced 0/255 GeoTIFF mask when source metadata supports it."""
    if metadata.get("crs") is None or metadata.get("transform") is None:
        return False
    profile = {
        "driver": "GTiff",
        "height": int(mask.shape[0]),
        "width": int(mask.shape[1]),
        "count": 1,
        "dtype": "uint8",
        "crs": metadata["crs"],
        "transform": metadata["transform"],
        "compress": "deflate",
        "predictor": 2,
    }
    if valid_mask.shape != mask.shape:
        raise ValueError("valid_mask dimensions do not match the change mask")
    with rasterio.Env(GDAL_TIFF_INTERNAL_MASK=True):
        with rasterio.open(output_path, "w", **profile) as destination:
            destination.write(mask.astype(np.uint8) * 255, 1)
            destination.write_mask(valid_mask.astype(np.uint8) * 255)
    return True


def validate_aoi_alignment(reference: RasterData, aoi_mask: RasterData) -> None:
    """Validate a single-band AOI mask on exactly the same spatial grid."""
    if aoi_mask.data.shape[0] != 1:
        raise ValueError("AOI mask must contain exactly one band")
    if reference.data.shape[1:] != aoi_mask.data.shape[1:]:
        raise ValueError("AOI mask dimensions must match the scene grid")
    reference_crs = reference.metadata.get("crs")
    aoi_crs = aoi_mask.metadata.get("crs")
    reference_transform = reference.metadata.get("transform")
    aoi_transform = aoi_mask.metadata.get("transform")
    if (reference_crs is None) != (aoi_crs is None):
        raise ValueError("AOI mask and scenes must both define a CRS or both omit geospatial metadata")
    if reference_crs is not None and reference_crs != aoi_crs:
        raise ValueError("AOI mask CRS must match the scene CRS")
    if (reference_transform is None) != (aoi_transform is None):
        raise ValueError("AOI mask and scenes must both define an affine transform or both omit it")
    if reference_transform is not None and not np.allclose(
        tuple(reference_transform)[:6], tuple(aoi_transform)[:6], rtol=1e-9, atol=1e-8
    ):
        raise ValueError("AOI mask geotransform must match the scene grid")
