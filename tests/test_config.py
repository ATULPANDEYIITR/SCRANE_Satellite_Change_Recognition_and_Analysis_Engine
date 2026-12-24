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
