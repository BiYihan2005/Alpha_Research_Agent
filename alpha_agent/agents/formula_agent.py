"""Hypothesis to DSL candidates, and one chance to repair illegal ones."""

from __future__ import annotations

import re

from alpha_agent.agents import load_prompt
from alpha_agent.dsl.operator_registry import list_operators
from alpha_agent.llm.base import LLMClient, LLMOutputError


def read_candidates(reply) -> list[dict]:
    """Keep well-formed items only. Formulas stay untouched and unjudged here."""
    if isinstance(reply, dict):
        reply = reply.get("candidates")
    if not isinstance(reply, list):
        raise LLMOutputError("模型没有返回候选公式列表。")
    result = []
    for i, item in enumerate(reply[:8]):
        if not isinstance(item, dict) or not isinstance(item.get("formula"), str):
            continue
        name = re.sub(r"\W+", "_", str(item.get("name") or f"candidate_{i + 1}"))[:40]
        result.append({"name": name, "title": str(item.get("title") or name)[:40], "formula": item["formula"].strip(),
                       "logic": str(item.get("logic") or "")[:300]})
    return result


class FormulaAgent:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    @staticmethod
    def language(fields: list[str]) -> dict:
        return {"fields": fields, "operators": [s.signature for s in list_operators(implemented=True)]}

    def run(self, hypothesis: dict, *, outcome: str, horizon: int, fields: list[str], related: list[dict]) -> list[dict]:
        reply = self.llm.generate_json("formula", load_prompt("formula"), {
            "hypothesis": hypothesis, "expected_outcome": outcome, "horizon_days": horizon, **self.language(fields),
            "earlier_experiments": [{k: r[k] for k in ("formula", "status", "reason")} for r in related],
        })
        drafts = read_candidates(reply)
        if not drafts:
            raise LLMOutputError("模型没有给出任何候选公式。")
        return drafts

    def repair(self, errors: list[dict], *, fields: list[str]) -> list[dict]:
        reply = self.llm.generate_json("repair", load_prompt("repair"), {"rejected": errors, **self.language(fields)})
        return read_candidates(reply)
