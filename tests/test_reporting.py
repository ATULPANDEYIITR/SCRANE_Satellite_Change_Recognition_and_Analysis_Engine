import json
import numpy as np
from rasterio.transform import from_origin
from rasterio.crs import CRS
from scrane.reporting import make_report, pixel_area_square_metres, summarize_regions, write_geojson, write_report

def test_region_summary_includes_centroid_bbox_and_metric_area(tmp_path):
    labels = np.zeros((5, 6), dtype=np.int32)
    labels[1:3, 2:5] = 1
    labels[4, 0] = 2
    regions = summarize_regions(labels, pixel_area_m2=100.0)
    assert regions[0]["area_pixels"] == 6
    assert regions[0]["centroid_pixel"] == {"x": 3.0, "y": 1.5}
    assert regions[0]["bbox_pixels"]["x_max_exclusive"] == 5
    assert regions[0]["area_hectares"] == 0.06

def test_report_and_geojson_exports(tmp_path):
    target = tmp_path / "report.json"
    report = make_report(before_name="a.tif", after_name="b.tif", config={"method":"absolute"},
        threshold=2.0, valid_pixels=10, changed_pixels=2, regions=[], pixel_area_m2=None)
    write_report(report, target)
    assert json.loads(target.read_text())["metrics"]["changed_percent"] == 20
    transform = from_origin(500000, 4500000, 10, 10)
    mask = np.zeros((4, 4), dtype=bool)
    mask[1:3, 1:3] = True
    geojson = tmp_path / "regions.geojson"
    assert write_geojson(mask, transform, CRS.from_epsg(32643), geojson)
    assert json.loads(geojson.read_text())["features"]
    assert not write_geojson(mask, None, None, tmp_path / "no.geojson")

def test_pixel_area_only_for_projected_crs():
    transform = from_origin(0, 100, 10, 10)
    assert pixel_area_square_metres(CRS.from_epsg(32643), transform) == 100
    assert pixel_area_square_metres(CRS.from_epsg(4326), transform) is None
    assert pixel_area_square_metres(None, transform) is None
