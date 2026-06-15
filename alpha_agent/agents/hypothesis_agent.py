"""Agent that turns a research goal into a structured hypothesis."""

from __future__ import annotations

from alpha_agent.llm.base import LLMClient


class HypothesisAgent:
    """Generate investment hypotheses."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, research_goal: str) -> dict:
        schema = {
            "hypothesis": "string",
            "factor_family": "string",
            "variables": ["string"],
            "expected_direction": "positive|negative",
            "holding_period": "string",
            "risk_notes": ["string"],
        }
        return self.llm.generate_json(
            "You are a quantitative researcher. Return one structured hypothesis in JSON.",
            research_goal,
            schema,
        )
