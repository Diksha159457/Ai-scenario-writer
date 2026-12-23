from src.analytics import AnalyticsStore
from src.generator import Attempt, GenerationReport


def test_persistent_failed_generation(tmp_path):
    path = tmp_path / "metrics.sqlite3"
    report = GenerationReport(None, [Attempt(False, "provider", "private detail")], elapsed_s=1.5)
    AnalyticsStore(path).record(report, "model", "en")
    row = AnalyticsStore(path).rows()[0]
    assert row["success"] == 0
    assert row["attempts"] == 1
    assert row["latency"] == 1.5
    assert row["errors"] == '["provider"]'
    assert "private detail" not in str(row)


def test_empty_database(tmp_path):
    assert AnalyticsStore(tmp_path / "metrics.sqlite3").rows() == []
