import json
from types import SimpleNamespace

from src.analytics import AnalyticsStore
from src.generator import Attempt, CompletionText, GenerationReport, generate_with_report
from src.metrics import estimate_cost
from tests.test_generator import EN_INPUT, VALID_EN


def test_usage_and_cost(monkeypatch, tmp_path):
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=50)
    report = generate_with_report(EN_INPUT, completion=lambda **kw: CompletionText(json.dumps(VALID_EN), usage))
    assert report.usage_complete
    assert report.input_tokens == 100
    monkeypatch.setenv("SCENARIO_PRICING_JSON", '{"m":{"input":1,"output":2}}')
    cost = estimate_cost(report, "m")
    assert cost == 0.0002
    store = AnalyticsStore(tmp_path / "a.db")
    store.record(report, "m", "en", cost)
    assert store.rows()[0]["output_tokens"] == 50


def test_unknown_usage(monkeypatch):
    report = GenerationReport(None, [Attempt(False)])
    assert estimate_cost(report, "m") is None
    report.usage_responses = 1
    monkeypatch.setenv("SCENARIO_PRICING_JSON", "{}")
    assert estimate_cost(report, "m") is None
