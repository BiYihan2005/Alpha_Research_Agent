"""SQLite-backed factor store."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path


class FactorStore:
    """Persist factor candidates and evaluation metrics."""

    def __init__(self, db_path: str | Path = "alpha_agent.db") -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        schema_path = Path(__file__).with_name("schema.sql")
        with self._connect() as conn:
            conn.executescript(schema_path.read_text(encoding="utf-8"))

    def save_factor(self, factor: dict, hypothesis: dict, logic: str = "") -> int:
        """Insert one factor run and return row id."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO factors (
                    name, formula, hypothesis, logic, status, mean_rank_ic, icir, turnover,
                    max_corr_with_existing, complexity_score, final_score, metrics_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    factor.get("factor_name"),
                    factor.get("formula"),
                    json.dumps(hypothesis, ensure_ascii=False),
                    logic,
                    factor.get("status"),
                    factor.get("mean_rank_ic_5d"),
                    factor.get("icir_5d"),
                    factor.get("turnover"),
                    factor.get("max_corr_with_existing"),
                    factor.get("complexity_score"),
                    factor.get("final_score"),
                    json.dumps(factor, ensure_ascii=False, default=str),
                    datetime.utcnow().isoformat(),
                ),
            )
            return int(cur.lastrowid)

    def list_factors(self) -> list[dict]:
        """List saved factor rows."""
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM factors ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]

    def get_existing_factor_values(self) -> list:
        """Placeholder for future persisted factor-value recovery."""
        return []
