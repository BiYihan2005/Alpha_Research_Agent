"""Agent that proposes DSL formula factors."""

from __future__ import annotations

from alpha_agent.llm.base import LLMClient


class FormulaAgent:
    """Generate formula candidates."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, hypothesis: dict, count: int = 5, idea_cards: list[dict] | None = None) -> list[dict]:
        schema = [{"name": "string", "formula": "string", "logic": "string", "expected_direction": "positive|negative"}]
        prompt = f"Generate {count} WorldQuant-style formula factors for this hypothesis:\n{hypothesis}"
        if idea_cards:
            prompt += f"\n\nUse these IdeaCards as inspiration:\n{idea_cards}"
        formulas = self.llm.generate_json("Generate DSL formula factor candidates. Return JSON list only.", prompt, schema)
        return list(formulas)[:count]
