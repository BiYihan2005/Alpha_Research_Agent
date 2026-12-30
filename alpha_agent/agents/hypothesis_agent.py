"""Question to structured hypothesis."""

from __future__ import annotations

from alpha_agent.agents import load_prompt
from alpha_agent.llm.base import LLMClient, LLMOutputError


class HypothesisAgent:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, question: str, *, horizon: int, answers: dict, related: list[dict], hint: str | None = None) -> dict:
        reply = self.llm.generate_json("hypothesis", load_prompt("hypothesis"), {
            "question": question, "horizon_days": horizon, "user_choices": answers, "source_hint": hint,
            "earlier_experiments": [{k: r[k] for k in ("formula", "status", "reason")} for r in related],
        })
        if not isinstance(reply, dict) or not isinstance(reply.get("statement"), str) or not reply["statement"].strip():
            raise LLMOutputError("模型没有给出可检验的假设。")
        outcome = reply.get("outcome")
        return {
            "statement": reply["statement"].strip()[:300], "mechanism": str(reply.get("mechanism") or "模型未说明机制。")[:500],
            "falsify": str(reply.get("falsify") or "方向相反或样本外不成立。")[:300],
            "outcome": outcome if outcome in ("higher", "lower") else None,
        }
