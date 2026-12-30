import numpy as np
import pytest

from scrane.quality import summarize_radiometric_diagnostics


def test_radiometric_diagnostics_summarize_band_shifts_over_valid_pixels():
    before = np.zeros((2, 2, 3), dtype=np.float32)
    after = before.copy()
    after[0] = 2.0
    after[1] = -4.0
    valid = np.ones((2, 3), dtype=bool)
    valid[0, 0] = False

    result = summarize_radiometric_diagnostics(before, after, valid)

    assert result["valid_pixels"] == 5
    assert result["total_pixels"] == 6
    assert result["valid_coverage_percent"] == pytest.approx(100 * 5 / 6)
    assert result["bands"][0]["before_mean"] == 0.0
    assert result["bands"][0]["after_mean"] == 2.0
    assert result["bands"][0]["mean_delta"] == 2.0
    assert result["bands"][0]["median_delta"] == 2.0
    assert result["bands"][0]["mean_absolute_delta"] == 2.0
    assert result["bands"][0]["p95_absolute_delta"] == 2.0
    assert result["bands"][1]["mean_delta"] == -4.0


def test_radiometric_diagnostics_exclude_non_finite_pixels():
    before = np.zeros((1, 2, 2), dtype=np.float32)
    after = np.ones_like(before)
    before[0, 0, 0] = np.nan

    result = summarize_radiometric_diagnostics(before, after, np.ones((2, 2), dtype=bool))

    assert result["valid_pixels"] == 3
    assert result["bands"][0]["mean_delta"] == 1.0


@pytest.mark.parametrize(
    ("before", "after", "mask", "message"),
    [
        (np.zeros((2, 2)), np.zeros((2, 2)), np.ones((2, 2)), "identical"),
        (np.zeros((1, 2, 2)), np.zeros((1, 2, 2)), np.ones((3, 2)), "dimensions"),
        (np.zeros((1, 2, 2)), np.zeros((1, 2, 2)), np.zeros((2, 2)), "No finite valid"),
    ],
)
def test_radiometric_diagnostics_reject_invalid_inputs(before, after, mask, message):
    with pytest.raises(ValueError, match=message):
        summarize_radiometric_diagnostics(before, after, mask)


def test_radiometric_diagnostics_handle_integer_inputs_without_signed_overflow():
    before = np.full((1, 2, 2), 65535, dtype=np.uint16)
    after = np.full((1, 2, 2), 65534, dtype=np.uint16)

    result = summarize_radiometric_diagnostics(before, after, np.ones((2, 2), dtype=bool))

    assert result["bands"][0]["mean_delta"] == -1.0
    assert result["bands"][0]["mean_absolute_delta"] == 1.0
    assert result["bands"][0]["p95_absolute_delta"] == 1.0
