import numpy as np
import rasterio
from scripts.generate_demo import generate


def test_demo_generator_writes_four_bands_and_aligned_aoi(tmp_path):
    generate(tmp_path, seed=3)
    with rasterio.open(tmp_path / "before.tif") as before, rasterio.open(tmp_path / "after.tif") as after:
        assert before.count == 4
        assert before.shape == after.shape
        assert before.crs == after.crs
        assert before.transform == after.transform
    with rasterio.open(tmp_path / "aoi.tif") as aoi, rasterio.open(tmp_path / "before.tif") as before:
        assert aoi.count == 1
        assert aoi.shape == before.shape
        assert aoi.crs == before.crs
        assert aoi.transform == before.transform
        assert np.count_nonzero(aoi.read(1)) > 0
        assert np.count_nonzero(aoi.read(1)) < aoi.width * aoi.height
