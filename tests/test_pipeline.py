import json
import numpy as np
import rasterio
from PIL import Image
import pytest
from scrane.config import DetectionConfig
from scrane.pipeline import analyze_pair
from tests.conftest import write_geotiff

def test_pipeline_writes_visual_and_geospatial_outputs(tmp_path):
    before = np.zeros((3, 20, 20), dtype=np.float32)
    after = before.copy()
    after[:, 5:10, 6:11] = 30
    before_path = write_geotiff(tmp_path / "before.tif", before)
    after_path = write_geotiff(tmp_path / "after.tif", after)
    output_dir = tmp_path / "results"
    result = analyze_pair(before_path, after_path, output_dir, DetectionConfig(min_component_area=2))
    report = result["report"]
    assert report["metrics"]["changed_pixels"] == 25
    assert report["metrics"]["region_count"] == 1
    assert report["schema_version"] == "1.2"
    assert report["engine"]["version"] == "1.2.0"
    assert report["radiometric_diagnostics"]["valid_pixels"] == 400
    assert report["radiometric_diagnostics"]["bands"][0]["mean_delta"] == 1.875
    assert report["metrics"]["changed_area_m2"] == 2500
    assert {p.name for p in output_dir.iterdir()} == {"change_mask.png", "change_score.png", "change_overlay.png", "change_evidence.png", "report.json", "change_mask.tif", "change_regions.geojson"}
    with rasterio.open(output_dir / "change_mask.tif") as mask:
        assert mask.crs.to_epsg() == 32643
        assert int(mask.read(1).sum() / 255) == 25
        assert mask.dataset_mask().all()
    assert json.loads((output_dir / "report.json").read_text())["metrics"]["changed_pixels"] == 25
    assert json.loads((output_dir / "change_regions.geojson").read_text())["features"]
    assert Image.open(output_dir / "change_overlay.png").size == (20, 20)

def test_pipeline_writes_outputs_for_non_geospatial_pngs(tmp_path):
    before = np.zeros((16, 16), dtype=np.uint8)
    after = before.copy()
    after[4:9, 5:10] = 200
    Image.fromarray(before).save(tmp_path / "before.png")
    Image.fromarray(after).save(tmp_path / "after.png")
    result = analyze_pair(tmp_path / "before.png", tmp_path / "after.png", tmp_path / "output", DetectionConfig(threshold_mode="fixed", threshold=10, min_component_area=1))
    assert result["report"]["metrics"]["changed_pixels"] == 25
    assert not (tmp_path / "output" / "change_mask.tif").exists()

def test_pipeline_rejects_misaligned_and_empty_inputs(tmp_path):
    before = write_geotiff(tmp_path / "before.tif", np.zeros((1, 5, 5), np.float32))
    after = write_geotiff(tmp_path / "after.tif", np.zeros((1, 5, 5), np.float32), transform=rasterio.transform.from_origin(500020, 4500000, 10, 10))
    with pytest.raises(ValueError, match="geotransforms differ"):
        analyze_pair(before, after, tmp_path / "bad")
    invalid = np.full((1, 5, 5), -9999, dtype=np.float32)
    empty_a = write_geotiff(tmp_path / "empty-a.tif", invalid)
    empty_b = write_geotiff(tmp_path / "empty-b.tif", invalid)
    with pytest.raises(ValueError, match="no pixels valid"):
        analyze_pair(empty_a, empty_b, tmp_path / "empty")


def test_pipeline_applies_aoi_mask_and_reports_it(tmp_path):
    before = np.zeros((2, 8, 8), dtype=np.float32)
    after = np.ones_like(before) * 20
    before_path = write_geotiff(tmp_path / "before.tif", before)
    after_path = write_geotiff(tmp_path / "after.tif", after)
    aoi_data = np.zeros((1, 8, 8), dtype=np.uint8)
    aoi_data[:, :4, :] = 1
    aoi_path = write_geotiff(tmp_path / "aoi.tif", aoi_data, nodata=None)
    result = analyze_pair(
        before_path, after_path, tmp_path / "aoi-results",
        DetectionConfig(threshold_mode="fixed", threshold=2, min_component_area=1),
        aoi_mask_path=aoi_path,
    )
    assert result["report"]["metrics"]["valid_pixels"] == 32
    assert result["report"]["metrics"]["changed_pixels"] == 32
    assert result["report"]["inputs"]["aoi_mask"] == "aoi.tif"
    assert (tmp_path / "aoi-results" / "change_evidence.png").exists()


def test_pipeline_rejects_aoi_mask_on_different_grid(tmp_path):
    before = write_geotiff(tmp_path / "before.tif", np.zeros((1, 5, 5), np.float32))
    after = write_geotiff(tmp_path / "after.tif", np.ones((1, 5, 5), np.float32))
    aoi = write_geotiff(
        tmp_path / "aoi.tif", np.ones((1, 5, 5), np.uint8),
        transform=rasterio.transform.from_origin(500010, 4500000, 10, 10), nodata=None,
    )
    with pytest.raises(ValueError, match="geotransform"):
        analyze_pair(before, after, tmp_path / "bad-aoi", aoi_mask_path=aoi)

