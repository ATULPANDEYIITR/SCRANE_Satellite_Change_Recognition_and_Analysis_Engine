import numpy as np
from scrane.cli import main

def test_cli_runs_analysis_and_writes_report(tmp_path, capsys):
    before = np.zeros((1, 12, 12), dtype=np.float32)
    after = before.copy()
    after[:, 3:6, 4:7] = 10
    before_path, after_path = tmp_path / "before.npy", tmp_path / "after.npy"
    np.save(before_path, before)
    np.save(after_path, after)
    output = tmp_path / "run"
    result = main(["analyze", str(before_path), str(after_path), "--output", str(output), "--threshold-mode", "fixed", "--threshold", "2", "--min-area", "1"])
    assert result == 0
    assert (output / "report.json").exists()
    assert "analysis complete" in capsys.readouterr().out.lower()

def test_cli_returns_nonzero_for_missing_input(tmp_path):
    assert main(["analyze", str(tmp_path / "missing.tif"), str(tmp_path / "other.tif")]) == 2
