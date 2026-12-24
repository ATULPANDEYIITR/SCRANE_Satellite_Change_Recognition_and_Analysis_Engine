import numpy as np
import pytest
from scrane.config import DetectionConfig
from scrane.detection import calculate_change_score, detect_changes, otsu_threshold, resolve_threshold

def test_unchanged_scene_produces_empty_mask():
    before = np.zeros((3, 20, 20), dtype=np.float32)
    result = detect_changes(before, before.copy(), np.ones((20, 20), bool), DetectionConfig(threshold_mode="fixed", threshold=0, min_component_area=1))
    assert not result.mask.any()
    assert result.component_count == 0
    assert result.threshold == 0

def test_otsu_detects_contiguous_changed_patch():
    before = np.zeros((3, 30, 30), dtype=np.float32)
    after = before.copy()
    after[:, 8:16, 10:18] = 40
    result = detect_changes(before, after, np.ones((30, 30), bool), DetectionConfig(min_component_area=4))
    assert result.mask.sum() == 64
    assert result.component_count == 1
    assert result.threshold > 0

def test_quantile_and_fixed_threshold_modes():
    before = np.zeros((1, 10, 10), dtype=np.float32)
    after = before.copy()
    after[0, 1:3, 1:3] = 12
    valid = np.ones((10, 10), bool)
    quantile = detect_changes(before, after, valid, DetectionConfig(threshold_mode="quantile", quantile=0.95, min_component_area=1))
    fixed = detect_changes(before, after, valid, DetectionConfig(threshold_mode="fixed", threshold=5, min_component_area=1))
    assert quantile.mask.sum() == 4
    assert fixed.mask.sum() == 4

def test_relative_metric_is_finite_for_zero_inputs():
    zeros = np.zeros((2, 4, 4), dtype=np.float32)
    score = calculate_change_score(zeros, zeros, np.ones((4, 4), bool), "relative")
    assert np.isfinite(score).all()
    assert np.all(score == 0)

def test_cosine_metric_detects_spectral_direction_change():
    before = np.zeros((2, 2, 2), dtype=np.float32)
    after = np.zeros_like(before)
    before[0] = 10
    after[1] = 10
    score = calculate_change_score(before, after, np.ones((2, 2), bool), "cosine")
    assert np.allclose(score, np.pi / 2)

def test_invalid_pixels_are_excluded():
    before = np.zeros((1, 4, 4), dtype=np.float32)
    after = np.ones_like(before) * 20
    valid = np.ones((4, 4), bool)
    valid[0, 0] = False
    result = detect_changes(before, after, valid, DetectionConfig(threshold_mode="fixed", threshold=10, min_component_area=1))
    assert result.mask[0, 0] == 0
    assert result.mask.sum() == 15

def test_minimum_component_area_removes_small_regions():
    before = np.zeros((1, 8, 8), dtype=np.float32)
    after = before.copy()
    after[0, 0:2, 0:2] = 10
    after[0, 6, 6] = 10
    result = detect_changes(before, after, np.ones((8, 8), bool), DetectionConfig(threshold_mode="fixed", threshold=1, min_component_area=2))
    assert result.mask.sum() == 4
    assert result.component_count == 1
    assert not result.mask[6, 6]

def test_connectivity_changes_region_count():
    before = np.zeros((1, 3, 3), dtype=np.float32)
    after = before.copy()
    after[0, 0, 0] = after[0, 1, 1] = 10
    valid = np.ones((3, 3), bool)
    four = detect_changes(before, after, valid, DetectionConfig(threshold_mode="fixed", threshold=1, connectivity=4, min_component_area=1))
    eight = detect_changes(before, after, valid, DetectionConfig(threshold_mode="fixed", threshold=1, connectivity=8, min_component_area=1))
    assert four.component_count == 2
    assert eight.component_count == 1

def test_otsu_rejects_empty_samples():
    with pytest.raises(ValueError, match="valid pixels"):
        otsu_threshold(np.array([], dtype=np.float32))

def test_threshold_respects_valid_mask():
    score = np.array([[0, 0, 10], [0, 1, 1]], dtype=np.float32)
    valid = np.array([[True, True, False], [True, True, True]])
    threshold = resolve_threshold(score, valid, DetectionConfig(threshold_mode="quantile", quantile=0.75))
    assert threshold < 10

def test_score_validation_and_selected_bands():
    a = np.zeros((3, 2, 2), dtype=np.float32)
    b = a.copy()
    b[2] = 3
    result = detect_changes(a, b, np.ones((2, 2), bool), DetectionConfig(threshold_mode="fixed", threshold=1, min_component_area=1, selected_bands=(3,)))
    assert result.mask.all()
    with pytest.raises(ValueError, match="missing band"):
        detect_changes(a[:2], b[:2], np.ones((2, 2), bool), DetectionConfig(selected_bands=(3,)))
    with pytest.raises(ValueError):
        calculate_change_score(a, b[:, :1], np.ones((2, 2), bool))
    with pytest.raises(ValueError):
        calculate_change_score(a, b, np.ones((3, 3), bool), "invalid")


def test_robust_metric_suppresses_global_additive_offset_and_detects_local_outlier():
    before = np.full((2, 12, 12), 10.0, dtype=np.float32)
    after = before + 2.0
    after[:, 4:8, 5:9] += 15.0
    valid = np.ones((12, 12), dtype=bool)
    score = calculate_change_score(before, after, valid, "robust")
    assert np.all(score[0:3, 0:3] == 0)
    assert np.all(score[4:8, 5:9] > 1000)


def test_ensemble_metric_is_normalized_and_finite():
    before = np.ones((3, 10, 10), dtype=np.float32)
    after = before.copy()
    after[:, 3:7, 3:7] += 4
    score = calculate_change_score(before, after, np.ones((10, 10), bool), "ensemble")
    assert np.isfinite(score).all()
    assert float(score.min()) >= 0
    assert float(score.max()) <= 1
    assert score[4, 4] > score[0, 0]


def test_spectral_index_mode_uses_ordered_one_based_band_pair():
    before = np.zeros((2, 5, 5), dtype=np.float32)
    before[0] = 0.8
    before[1] = 0.2
    after = before.copy()
    after[0, 2:4, 2:4] = 0.4
    after[1, 2:4, 2:4] = 0.4
    config = DetectionConfig(
        method="index", spectral_index="ndvi", index_bands=(1, 2),
        threshold_mode="fixed", threshold=0.2, min_component_area=1,
    )
    result = detect_changes(before, after, np.ones((5, 5), bool), config)
    assert result.mask.sum() == 4


def test_evidence_percentile_is_empirical_rank_not_probability():
    from scrane.detection import evidence_percentile
    score = np.array([[0, 0, 1, 2]], dtype=np.float32)
    ranks = evidence_percentile(score, np.ones((1, 4), bool))
    assert np.allclose(ranks, [[16.666666, 16.666666, 66.666664, 100.0]])
    assert np.all(evidence_percentile(np.ones((2, 2), np.float32), np.ones((2, 2), bool)) == 50)



def test_evidence_percentile_handles_single_valid_pixel_as_neutral_rank():
    from scrane.detection import evidence_percentile
    score = np.array([[9.0, 0.0]], dtype=np.float32)
    valid = np.array([[True, False]])
    ranks = evidence_percentile(score, valid)
    assert ranks[0, 0] == 50.0
    assert ranks[0, 1] == 0.0


def test_ensemble_handles_very_large_finite_weights_without_overflow():
    before = np.ones((3, 8, 8), dtype=np.float32)
    after = before.copy()
    after[:, 2:6, 2:6] += 3
    config = DetectionConfig(
        method="ensemble", ensemble_weights=(1e308, 1e308, 1e308),
        threshold_mode="quantile", quantile=0.8, min_component_area=1,
    )
    result = detect_changes(before, after, np.ones((8, 8), bool), config)
    assert np.isfinite(result.score).all()
