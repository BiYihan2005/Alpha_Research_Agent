"""Finished run to ideas for the next one. Numbers come from the run, not the model."""

from __future__ import annotations

from alpha_agent.agents import load_prompt
from alpha_agent.agents.formula_agent import FormulaAgent, read_candidates
from alpha_agent.llm.base import LLMClient


class CritiqueAgent:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, record: dict) -> list[dict]:
        summary = [{"formula": r["formula"], "status": r["status"], "reason": r["reason"],
                    "failed_checks": [c for c in r.get("checks", []) if not c["passed"]]} for r in record["results"]]
        reply = self.llm.generate_json("critique", load_prompt("critique"), {
            "hypothesis": record["hypothesis"], "results": summary, **FormulaAgent.language(record["dataset"]["fields"])})
        return read_candidates(reply)
