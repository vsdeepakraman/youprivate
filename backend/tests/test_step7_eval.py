from pathlib import Path

from eval.run_eval import evaluate_csv


def test_eval_50_labeled_videos_zero_false_allows(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "true")
    csv_path = Path(__file__).resolve().parents[1] / "eval" / "labeled_videos.csv"
    metrics = evaluate_csv(csv_path)

    assert metrics["total"] == 50
    assert metrics["false_allow_count"] == 0
    assert metrics["false_block_count"] == 0
    assert metrics["exact_matches"] == 50
