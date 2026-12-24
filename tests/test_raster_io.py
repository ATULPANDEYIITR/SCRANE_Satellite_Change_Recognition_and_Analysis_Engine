import numpy as np
import pytest
from PIL import Image
from rasterio.transform import from_origin
from scrane.raster_io import load_raster, validate_alignment, validate_aoi_alignment, write_geotiff_mask
from tests.conftest import write_geotiff

def test_loads_grayscale_and_rgb_png(tmp_path):
    gray = tmp_path / "gray.png"
    Image.fromarray(np.arange(100, dtype=np.uint8).reshape(10, 10)).save(gray)
    assert load_raster(gray).data.shape == (1, 10, 10)
    rgb = tmp_path / "rgb.png"
    pixels = np.zeros((12, 14, 3), dtype=np.uint8)
    pixels[..., 0] = 100
    Image.fromarray(pixels).save(rgb)
    loaded = load_raster(rgb)
    assert loaded.data.shape == (3, 12, 14)
    assert np.all(loaded.data[0] == 100)

def test_loads_bands_first_npy_and_geotiff(tmp_path):
    npy = tmp_path / "scene.npy"
    np.save(npy, np.ones((3, 12, 14), dtype=np.float32))
    assert load_raster(npy).data.shape == (3, 12, 14)
    tif = write_geotiff(tmp_path / "scene.tif", np.ones((2, 8, 9), dtype=np.float32))
    loaded = load_raster(tif)
    assert loaded.data.shape == (2, 8, 9)
    assert loaded.metadata["crs"].to_epsg() == 32643
    assert loaded.metadata["transform"] == from_origin(500000, 4500000, 10, 10)

def test_alignment_rejects_dimensions_and_transform(tmp_path):
    first = load_raster(write_geotiff(tmp_path / "a.tif", np.zeros((1, 5, 5), np.float32)))
    second = load_raster(write_geotiff(tmp_path / "b.tif", np.zeros((1, 6, 5), np.float32)))
    with pytest.raises(ValueError, match="identical"):
        validate_alignment(first, second)
    other = load_raster(write_geotiff(tmp_path / "c.tif", np.zeros((1, 5, 5), np.float32), transform=from_origin(500010, 4500000, 10, 10)))
    with pytest.raises(ValueError, match="geotransforms differ"):
        validate_alignment(first, other)

def test_nodata_is_excluded_and_file_errors_are_actionable(tmp_path):
    array = np.ones((1, 5, 5), dtype=np.float32)
    array[0, 0, 0] = -9999
    raster = load_raster(write_geotiff(tmp_path / "nodata.tif", array, nodata=-9999))
    assert not raster.valid_mask[0, 0]
    assert raster.valid_mask.sum() == 24
    with pytest.raises(FileNotFoundError):
        load_raster(tmp_path / "missing.tif")
    scalar = tmp_path / "scalar.npy"
    np.save(scalar, np.array([1, 2, 3]))
    with pytest.raises(ValueError, match="at least two dimensions"):
        load_raster(scalar)

def test_raster_pixel_limit_and_geotiff_mask(tmp_path, monkeypatch):
    import scrane.raster_io as rio
    image = tmp_path / "large.png"
    Image.fromarray(np.zeros((10, 10), dtype=np.uint8)).save(image)
    monkeypatch.setattr(rio, "MAX_RASTER_PIXELS", 50)
    with pytest.raises(ValueError, match="pixel limit"):
        load_raster(image)
    output = tmp_path / "out.tif"
    mask = np.zeros((2, 2), dtype=bool)
    valid = np.array([[True, False], [True, True]])
    metadata = {"crs": "EPSG:32643", "transform": from_origin(500000, 4500000, 10, 10)}
    assert write_geotiff_mask(mask, valid, metadata, output)
    import rasterio
    with rasterio.open(output) as ds:
        assert ds.dataset_mask()[0, 1] == 0

    
def test_aoi_alignment_accepts_matching_single_band_mask_and_rejects_shift(tmp_path):
    from scrane.raster_io import validate_aoi_alignment
    scene = load_raster(write_geotiff(tmp_path / "scene.tif", np.zeros((2, 5, 5), np.float32)))
    mask = load_raster(write_geotiff(tmp_path / "mask.tif", np.ones((1, 5, 5), np.uint8), nodata=None))
    validate_aoi_alignment(scene, mask)
    shifted = load_raster(write_geotiff(
        tmp_path / "shifted.tif", np.ones((1, 5, 5), np.uint8),
        transform=from_origin(500010, 4500000, 10, 10), nodata=None,
    ))
    with pytest.raises(ValueError, match="geotransform"):
        validate_aoi_alignment(scene, shifted)


def test_raster_sample_and_band_limits_are_enforced(tmp_path, monkeypatch):
    import scrane.raster_io as rio
    path = tmp_path / "many-bands.npy"
    np.save(path, np.ones((3, 10, 10), dtype=np.float32))
    monkeypatch.setattr(rio, "MAX_RASTER_SAMPLES", 100)
    with pytest.raises(ValueError, match="sample memory limit"):
        load_raster(path)
    monkeypatch.setattr(rio, "MAX_RASTER_SAMPLES", 1000)
    monkeypatch.setattr(rio, "MAX_RASTER_BANDS", 2)
    with pytest.raises(ValueError, match="band limit"):
        load_raster(path)

