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
