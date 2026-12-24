"""FastAPI application and advanced local-first analysis workbench."""

from __future__ import annotations

import base64
import logging
import os
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import DetectionConfig
from .pipeline import analyze_pair
from .raster_io import MAX_RASTER_BANDS, MAX_RASTER_PIXELS, MAX_RASTER_SAMPLES

LOGGER = logging.getLogger("scrane.api")
WEB_DIR = Path(__file__).resolve().parent / "web"
ALLOWED_SUFFIXES = {".tif", ".tiff", ".jp2", ".img", ".png", ".jpg", ".jpeg", ".bmp", ".npy", ".npz"}
MAX_UPLOAD_BYTES = max(1, int(os.getenv("SCRANE_MAX_UPLOAD_MB", "100"))) * 1024 * 1024

app = FastAPI(
    title="SCRANE | Satellite Change Intelligence",
    description="Analyze aligned before/after satellite rasters and inspect detected change regions.",
    version=__version__,
    docs_url="/docs",
    redoc_url=None,
)
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health", tags=["Operations"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "SCRANE", "version": __version__}


@app.get("/api/config", tags=["Operations"])
def public_config() -> dict[str, object]:
    return {
        "methods": ["absolute", "relative", "cosine", "robust", "ensemble", "index"],
        "spectral_indices": ["ndvi", "ndwi", "mndwi", "ndbi"],
        "threshold_modes": ["otsu", "quantile", "fixed"],
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "max_raster_pixels": MAX_RASTER_PIXELS,
        "max_raster_samples": MAX_RASTER_SAMPLES,
        "max_raster_bands": MAX_RASTER_BANDS,
        "version": __version__,
    }


async def _read_upload(upload: UploadFile, field_name: str) -> bytes:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=415,
            detail=f"{field_name} must be a GeoTIFF, JP2, common image, or NumPy raster file",
        )
    payload = await upload.read(MAX_UPLOAD_BYTES + 1)
    if not payload:
        raise HTTPException(status_code=400, detail=f"{field_name} is empty")
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="An uploaded file exceeds the configured size limit")
    return payload


def _encode_image(path: str) -> str:
    encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@app.post("/api/analyze", tags=["Analysis"])
async def analyze(
    before_file: Annotated[UploadFile, File(description="Earlier/reference raster")],
    after_file: Annotated[UploadFile, File(description="Later/comparison raster")],
    aoi_mask_file: Annotated[UploadFile | None, File(description="Optional one-band area-of-interest mask")] = None,
    method: Annotated[str, Form()] = "absolute",
    threshold_mode: Annotated[str, Form()] = "otsu",
    threshold: Annotated[float | None, Form()] = None,
    quantile: Annotated[float, Form()] = 0.98,
    min_component_area: Annotated[int, Form()] = 4,
    connectivity: Annotated[int, Form()] = 8,
    selected_bands: Annotated[str, Form()] = "",
    spectral_index: Annotated[str, Form()] = "",
    index_bands: Annotated[str, Form()] = "",
    ensemble_weights: Annotated[str, Form()] = "0.4,0.3,0.3",
) -> dict[str, object]:
    """Run a bounded analysis request and return metrics plus preview images."""
    try:
        before_payload = await _read_upload(before_file, "before_file")
        after_payload = await _read_upload(after_file, "after_file")
        aoi_payload = (
            await _read_upload(aoi_mask_file, "aoi_mask_file")
            if aoi_mask_file is not None and aoi_mask_file.filename
            else None
        )
        bands = tuple(int(part.strip()) for part in selected_bands.split(",") if part.strip()) or None
        parsed_index_bands = tuple(int(part.strip()) for part in index_bands.split(",") if part.strip()) or None
        if parsed_index_bands is not None and len(parsed_index_bands) != 2:
            raise ValueError("index_bands must contain exactly two comma-separated band numbers")
        weights = tuple(float(part.strip()) for part in ensemble_weights.split(",") if part.strip())
        if len(weights) != 3:
            raise ValueError("ensemble_weights must contain three comma-separated values")
        config = DetectionConfig(
            method=method,  # type: ignore[arg-type]
            threshold_mode=threshold_mode,  # type: ignore[arg-type]
            threshold=threshold,
            quantile=quantile,
            min_component_area=min_component_area,
            connectivity=connectivity,
            selected_bands=bands,
            spectral_index=spectral_index or None,  # type: ignore[arg-type]
            index_bands=parsed_index_bands,  # type: ignore[arg-type]
            ensemble_weights=weights,  # type: ignore[arg-type]
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException:
        raise
    finally:
        await before_file.close()
        await after_file.close()
        if aoi_mask_file is not None:
            await aoi_mask_file.close()

    before_suffix = Path(before_file.filename or "before.tif").suffix.lower()
    after_suffix = Path(after_file.filename or "after.tif").suffix.lower()
    aoi_suffix = Path(aoi_mask_file.filename or "aoi.tif").suffix.lower() if aoi_mask_file else None
    try:
        with tempfile.TemporaryDirectory(prefix="scrane-") as temp_dir:
            root = Path(temp_dir)
            before_path = root / f"before{before_suffix}"
            after_path = root / f"after{after_suffix}"
            output_path = root / "output"
            before_path.write_bytes(before_payload)
            after_path.write_bytes(after_payload)
            aoi_path = None
            if aoi_payload is not None and aoi_suffix is not None:
                aoi_path = root / f"aoi{aoi_suffix}"
                aoi_path.write_bytes(aoi_payload)
            try:
                result = analyze_pair(before_path, after_path, output_path, config, aoi_path)
            except (ValueError, FileNotFoundError) as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except Exception as exc:  # Keep diagnostics in logs, not response bodies.
                LOGGER.exception("Unexpected analysis failure")
                raise HTTPException(status_code=500, detail="Analysis failed. Check server logs.") from exc
            return {
                "report": result["report"],
                "images": {key: _encode_image(path) for key, path in result["images"].items()},
            }
    except HTTPException:
        raise
