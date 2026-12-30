"""Experiment memory. It is read as well as written.

Three later decisions depend on it:

* an identical experiment is returned from memory instead of being recomputed;
* the number of different formulas already tried on the same data sets the
  significance threshold for the next one;
* formulas that passed before are recomputed and used in the redundancy check.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tokens(formula: str) -> set[str]:
    """Fields and operators used by a formula, for finding related experiments."""
    return set(re.findall(r"[a-z_]{2,}", formula))


class ExperimentStore:
    """SQLite store. ``":memory:"`` keeps everything inside the process."""

    def __init__(self, path: str | Path = "alpha_agent.db") -> None:
        self.path = str(path)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    def close(self) -> None:
        self.db.close()

    def save_run(self, record: dict) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?)",
                (record["run_id"], record.get("parent_run_id"), record["created_at"], record["question"],
                 record["dataset"]["fingerprint"], record["spec"]["horizon"], record["status"],
                 json.dumps(record, ensure_ascii=False)),
            )

    def save_experiment(self, run: dict, result: dict) -> int:
        with self.db:
            cursor = self.db.execute(
                """INSERT INTO experiments (run_id,name,role,formula,canonical,cache_key,dataset_fp,horizon,direction,
                   status,measured,opened_out_sample,reused_from,result_json,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (run["run_id"], result["name"], result["role"], result["formula"], result.get("canonical"),
                 result.get("cache_key"), run["dataset"]["fingerprint"], run["spec"]["horizon"], result["direction"],
                 result["status"], int(bool(result.get("in_sample"))), int(bool(result.get("out_sample"))),
                 result.get("reused_from"), json.dumps(result, ensure_ascii=False), now()),
            )
        return int(cursor.lastrowid)

    def find(self, cache_key: str) -> dict | None:
        """The original result of an identical experiment, if there is one."""
        row = self.db.execute(
            "SELECT id, run_id, result_json FROM experiments WHERE cache_key=? AND reused_from IS NULL ORDER BY id LIMIT 1", (cache_key,)
        ).fetchone()
        return {"id": row["id"], "run_id": row["run_id"], "result": json.loads(row["result_json"])} if row else None

    def tried(self, dataset_fp: str, horizon: int) -> set[str]:
        """Different candidate formulas whose statistics were seen on this data."""
        rows = self.db.execute(
            "SELECT DISTINCT canonical FROM experiments WHERE dataset_fp=? AND horizon=? AND role='candidate' AND measured=1", (dataset_fp, horizon)
        )
        return {row[0] for row in rows}

    def passed(self, dataset_fp: str, horizon: int) -> list[dict]:
        rows = self.db.execute(
            """SELECT MIN(id) AS id, name, formula, canonical FROM experiments
               WHERE dataset_fp=? AND horizon=? AND status='passed' GROUP BY canonical ORDER BY id""", (dataset_fp, horizon)
        )
        return [dict(row) for row in rows]

    def recent(self, dataset_fp: str, limit: int = 8) -> list[dict]:
        """Latest different experiments on this data, so a model can avoid repeating them."""
        rows = self.db.execute(
            """SELECT formula, status, result_json FROM experiments WHERE dataset_fp=? AND role='candidate' AND reused_from IS NULL
               ORDER BY id DESC LIMIT ?""", (dataset_fp, limit)
        )
        return [{"formula": r["formula"], "status": r["status"], "reason": json.loads(r["result_json"]).get("reason", "")} for r in rows]

    def related(self, formulas: list[str], limit: int = 5) -> list[dict]:
        """Earlier experiments that use similar fields and operators, failures included."""
        wanted = [tokens(f) for f in formulas]
        rows = self.db.execute(
            """SELECT e.id, e.run_id, e.name, e.formula, e.status, e.dataset_fp, e.horizon, e.result_json, r.question FROM experiments e
               JOIN runs r USING (run_id) WHERE e.role='candidate' AND e.reused_from IS NULL ORDER BY e.id DESC LIMIT 500"""
        ).fetchall()
        scored = []
        for row in rows:
            have = tokens(row["formula"])
            score = max((len(have & w) / len(have | w) for w in wanted if have | w), default=0)
            if score >= 0.5:
                item = {k: row[k] for k in ("id", "run_id", "name", "formula", "status", "dataset_fp", "horizon", "question")}
                result = json.loads(row["result_json"])
                item["similarity"] = round(score, 2)
                item["reason"] = result.get("reason", "")
                scored.append(item)
        return sorted(scored, key=lambda r: (-r["similarity"], -r["id"]))[:limit]

    def history(self, limit: int = 100) -> list[dict]:
        rows = self.db.execute("SELECT record_json FROM runs ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,))
        return [json.loads(row[0]) for row in rows]

    def run(self, run_id: str) -> dict | None:
        row = self.db.execute("SELECT record_json FROM runs WHERE run_id=?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None
