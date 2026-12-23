"""Cost estimates use explicitly configured USD per million token rates."""

import json
import math
import os

from .generator import GenerationReport


def estimate_cost(report: GenerationReport, model: str) -> float | None:
    if not report.usage_complete:
        return None
    try:
        rates = json.loads(os.getenv("SCENARIO_PRICING_JSON", "{}"))[model]
        a, b = float(rates["input"]), float(rates["output"])
        if not all(math.isfinite(x) and x >= 0 for x in (a, b)):
            return None
        return (report.input_tokens * a + report.output_tokens * b) / 1_000_000
    except (ValueError, TypeError, KeyError):
        return None
