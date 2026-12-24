"""FastAPI service and local-first analysis workbench."""
from __future__ import annotations
import base64
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import DetectionConfig
from .pipeline import analyze_pair
from .raster_io import MAX_RASTER_PIXELS

LOGGER = logging.getLogger("scrane.api")
WEB_DIR = Path(__file__).resolve().parent / "web"
ALLOWED_SUFFIXES = {".tif", ".tiff", ".jp2", ".img", ".png", ".jpg", ".jpeg", ".bmp", ".npy", ".npz"}
MAX_UPLOAD_BYTES = max(1, int(os.getenv("SCRANE_MAX_UPLOAD_MB", "100"))) * 1024 * 1024

app = FastAPI(
    title="SCRANE | Satellite Change Intelligence",
    description="Analyze aligned before/after satellite rasters and inspect detected change regions.",
    version=__version__,
    docs_url="/docs",
)
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")

@app.get("/api/health", tags=["Operations"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "SCRANE", "version": __version__}

@app.get("/api/config", tags=["Operations"])
def public_config() -> dict[str, Any]:
    return {
        "methods": ["absolute", "relative", "cosine"],
        "threshold_modes": ["otsu", "quantile", "fixed"],
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "max_raster_pixels": MAX_RASTER_PIXELS,
        "version": __version__,
    }

async def _read_upload(upload: UploadFile, field_name: str) -> bytes:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(415, field_name + " has an unsupported file extension")
    payload = await upload.read(MAX_UPLOAD_BYTES + 1)
    if not payload:
        raise HTTPException(400, field_name + " is empty")
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "An uploaded file exceeds the configured size limit")
    return payload

def _image_data_url(path: str) -> str:
    encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return "data:image/png;base64," + encoded

@app.post("/api/analyze", tags=["Analysis"])
async def analyze(
    before_file: UploadFile = File(...),
    after_file: UploadFile = File(...),
    method: str = Form("absolute"),
    threshold_mode: str = Form("otsu"),
    threshold: float | None = Form(None),
    quantile: float = Form(0.98),
    min_component_area: int = Form(4),
    connectivity: int = Form(8),
    selected_bands: str = Form(""),
) -> dict[str, Any]:
    """Run a bounded analysis request and remove uploaded files after processing."""
    try:
        before_payload = await _read_upload(before_file, "before_file")
        after_payload = await _read_upload(after_file, "after_file")
        bands = tuple(int(part.strip()) for part in selected_bands.split(",") if part.strip()) or None
        config = DetectionConfig(
            method=method, threshold_mode=threshold_mode, threshold=threshold,
            quantile=quantile, min_component_area=min_component_area,
            connectivity=connectivity, selected_bands=bands,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        await before_file.close()
        await after_file.close()

    before_suffix = Path(before_file.filename or "before.tif").suffix.lower()
    after_suffix = Path(after_file.filename or "after.tif").suffix.lower()
    try:
        with tempfile.TemporaryDirectory(prefix="scrane-") as temporary:
            root = Path(temporary)
            before_path = root / ("before" + before_suffix)
            after_path = root / ("after" + after_suffix)
            before_path.write_bytes(before_payload)
            after_path.write_bytes(after_payload)
            try:
                result = analyze_pair(before_path, after_path, root / "outputs", config)
            except (ValueError, FileNotFoundError, OSError) as exc:
                raise HTTPException(422, str(exc)) from exc
            except Exception as exc:
                LOGGER.exception("Unexpected analysis failure")
                raise HTTPException(500, "Analysis failed. Check server logs.") from exc
            return {
                "report": result["report"],
                "images": {key: _image_data_url(path) for key, path in result["images"].items()},
            }
    except HTTPException:
        raise
