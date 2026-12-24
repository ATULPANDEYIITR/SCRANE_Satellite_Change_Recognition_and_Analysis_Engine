import pytest
from scrane.config import DetectionConfig

def test_default_config_is_valid():
    config = DetectionConfig()
    assert config.method == "absolute"
    assert config.threshold_mode == "otsu"
    assert config.connectivity == 8
    assert config.selected_bands is None

@pytest.mark.parametrize("values", [
    {"method": "unknown"}, {"threshold_mode": "adaptive"}, {"threshold_mode": "fixed"},
    {"threshold": -1}, {"quantile": 1.0}, {"min_component_area": 0},
    {"connectivity": 6}, {"selected_bands": ()}, {"selected_bands": (1, 1)}, {"selected_bands": (0,)},
])
def test_invalid_config_is_rejected(values):
    with pytest.raises(ValueError):
        DetectionConfig(**values)

def test_fixed_threshold_requires_a_value():
    with pytest.raises(ValueError, match="threshold is required"):
        DetectionConfig(threshold_mode="fixed")


def test_advanced_methods_require_explicit_index_mapping():
    with pytest.raises(ValueError, match="spectral_index"):
        DetectionConfig(method="index")
    with pytest.raises(ValueError, match="index_bands"):
        DetectionConfig(method="index", spectral_index="ndvi")
    with pytest.raises(ValueError, match="distinct"):
        DetectionConfig(method="index", spectral_index="ndvi", index_bands=(2, 2))
    with pytest.raises(ValueError, match="ensemble"):
        DetectionConfig(method="ensemble", ensemble_weights=(0, 0, 0))

