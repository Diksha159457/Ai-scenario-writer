"""Local, aggregate-only generation telemetry; no prompts or response text."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .generator import GenerationReport


class AnalyticsStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS generations (
                id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                model TEXT NOT NULL, language TEXT NOT NULL, success INTEGER NOT NULL,
                clean INTEGER NOT NULL, attempts INTEGER NOT NULL, latency REAL NOT NULL,
                errors TEXT NOT NULL)"""
            )

            columns = {row[1] for row in db.execute("PRAGMA table_info(generations)")}
            for name, kind in (
                ("input_tokens", "INTEGER"),
                ("output_tokens", "INTEGER"),
                ("estimated_cost", "REAL"),
                ("source", "TEXT"),
            ):
                if name not in columns:
                    db.execute(f"ALTER TABLE generations ADD COLUMN {name} {kind}")

    def record(
        self,
        report: GenerationReport,
        model: str,
        language: str,
        estimated_cost: float | None = None,
        source: str = "playground",
    ) -> None:
        errors = [a.error_kind for a in report.attempts if a.error_kind]
        clean = report.ok and not report.warnings
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """INSERT INTO generations (model, language, success, clean, attempts, latency, errors,
                input_tokens, output_tokens, estimated_cost, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    model,
                    language,
                    int(report.ok),
                    int(clean),
                    len(report.attempts),
                    report.total_latency_s,
                    json.dumps(errors),
                    report.input_tokens if report.usage_complete else None,
                    report.output_tokens if report.usage_complete else None,
                    estimated_cost if report.usage_complete else None,
                    source,
                ),
            )

    def rows(self) -> list[dict]:
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("SELECT * FROM generations ORDER BY id")]
