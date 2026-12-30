import io
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image
from scrane.api import app

client = TestClient(app)

def png_bytes(array):
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return buffer.getvalue()

def test_health_config_and_homepage():
    health = client.get("/api/health")
    assert health.status_code == 200 and health.json()["status"] == "ok"
    config = client.get("/api/config").json()
    assert "otsu" in config["threshold_modes"]
    home = client.get("/")
    assert home.status_code == 200 and "SCRANE" in home.text
    assert "/assets/styles.css" in home.text
    assert client.get("/assets/app.js").status_code == 200

def test_api_analyzes_uploaded_scenes():
    before = np.zeros((24, 24), dtype=np.uint8)
    after = before.copy()
    after[5:12, 6:13] = 180
    response = client.post("/api/analyze", files={
        "before_file": ("before.png", png_bytes(before), "image/png"),
        "after_file": ("after.png", png_bytes(after), "image/png"),
    }, data={"threshold_mode": "fixed", "threshold": "20", "min_component_area": "2"})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["report"]["metrics"]["changed_pixels"] == 49
    assert payload["report"]["metrics"]["region_count"] == 1
    assert payload["report"]["radiometric_diagnostics"]["valid_pixels"] == 576
    assert payload["report"]["radiometric_diagnostics"]["bands"][0]["p95_absolute_delta"] > 0
    assert payload["images"]["overlay"].startswith("data:image/png;base64,")

def test_api_rejects_unsupported_input_and_misalignment():
    unsupported = client.post("/api/analyze", files={
        "before_file": ("before.txt", b"not raster", "text/plain"),
        "after_file": ("after.png", png_bytes(np.zeros((4, 4), dtype=np.uint8)), "image/png"),
    })
    assert unsupported.status_code == 415
    mismatch = client.post("/api/analyze", files={
        "before_file": ("before.png", png_bytes(np.zeros((4, 4), dtype=np.uint8)), "image/png"),
        "after_file": ("after.png", png_bytes(np.zeros((5, 4), dtype=np.uint8)), "image/png"),
    })
    assert mismatch.status_code == 422
    assert "identical" in mismatch.json()["detail"]

def test_api_rejects_invalid_fixed_threshold():
    response = client.post("/api/analyze", files={
        "before_file": ("before.png", png_bytes(np.zeros((4, 4), dtype=np.uint8)), "image/png"),
        "after_file": ("after.png", png_bytes(np.zeros((4, 4), dtype=np.uint8)), "image/png"),
    }, data={"threshold_mode": "fixed"})
    assert response.status_code == 422


def test_api_accepts_optional_aoi_mask_and_returns_evidence_preview():
    before = np.zeros((16, 16), dtype=np.uint8)
    after = np.full((16, 16), 100, dtype=np.uint8)
    aoi = np.zeros((16, 16), dtype=np.uint8)
    aoi[:8, :] = 255
    response = client.post(
        "/api/analyze",
        files={
            "before_file": ("before.png", png_bytes(before), "image/png"),
            "after_file": ("after.png", png_bytes(after), "image/png"),
            "aoi_mask_file": ("aoi.png", png_bytes(aoi), "image/png"),
        },
        data={"threshold_mode": "fixed", "threshold": "10", "min_component_area": "1"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["report"]["metrics"]["valid_pixels"] == 128
    assert payload["report"]["metrics"]["changed_pixels"] == 128
    assert payload["report"]["inputs"]["aoi_mask"] == "aoi.png"
    assert payload["images"]["evidence"].startswith("data:image/png;base64,")


def test_api_supports_ensemble_metric_and_validates_index_mapping():
    before = np.zeros((8, 8), dtype=np.uint8)
    after = before.copy()
    after[2:6, 2:6] = 100
    ensemble = client.post(
        "/api/analyze",
        files={
            "before_file": ("before.png", png_bytes(before), "image/png"),
            "after_file": ("after.png", png_bytes(after), "image/png"),
        },
        data={"method": "ensemble", "threshold_mode": "quantile", "quantile": "0.8"},
    )
    assert ensemble.status_code == 200, ensemble.text
    assert ensemble.json()["report"]["configuration"]["method"] == "ensemble"

    invalid_index = client.post(
        "/api/analyze",
        files={
            "before_file": ("before.png", png_bytes(before), "image/png"),
            "after_file": ("after.png", png_bytes(after), "image/png"),
        },
        data={"method": "index", "spectral_index": "ndvi", "index_bands": "1,3"},
    )
    assert invalid_index.status_code == 422
    assert "missing band" in invalid_index.json()["detail"]


def test_api_runs_spectral_index_with_explicit_band_pair():
    before = np.zeros((2, 12, 12), dtype=np.float32)
    before[0] = 0.8
    before[1] = 0.2
    after = before.copy()
    after[0, 3:9, 3:9] = 0.4
    after[1, 3:9, 3:9] = 0.4
    before_buffer = io.BytesIO()
    after_buffer = io.BytesIO()
    np.save(before_buffer, before)
    np.save(after_buffer, after)
    response = client.post(
        "/api/analyze",
        files={
            "before_file": ("before.npy", before_buffer.getvalue(), "application/octet-stream"),
            "after_file": ("after.npy", after_buffer.getvalue(), "application/octet-stream"),
        },
        data={
            "method": "index", "spectral_index": "ndvi", "index_bands": "1,2",
            "threshold_mode": "fixed", "threshold": "0.2", "min_component_area": "1",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["report"]["metrics"]["changed_pixels"] == 36



def test_api_config_lists_advanced_analysis_limits_and_methods():
    config = client.get("/api/config").json()
    assert {"robust", "ensemble", "index"}.issubset(set(config["methods"]))
    assert {"ndvi", "ndwi", "mndwi", "ndbi"}.issubset(set(config["spectral_indices"]))
    assert config["max_raster_bands"] >= 1
    assert config["max_raster_samples"] >= config["max_raster_pixels"]


def test_api_treats_empty_optional_aoi_upload_as_not_provided():
    before = np.zeros((5, 5), dtype=np.uint8)
    after = np.ones((5, 5), dtype=np.uint8) * 50
    response = client.post(
        "/api/analyze",
        files={
            "before_file": ("before.png", png_bytes(before), "image/png"),
            "after_file": ("after.png", png_bytes(after), "image/png"),
            "aoi_mask_file": ("", b"", "application/octet-stream"),
        },
        data={"threshold_mode": "fixed", "threshold": "10", "min_component_area": "1"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["report"]["inputs"]["aoi_mask"] is None
