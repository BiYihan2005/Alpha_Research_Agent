"""Lightweight formula critique agent."""

from __future__ import annotations

from alpha_agent.llm.base import LLMClient


class CritiqueAgent:
    """Produce human-readable risk notes for candidates."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, candidates: list[dict]) -> str:
        return self.llm.generate_text(
            "You review formula alpha candidates for logic, complexity, leakage, and redundancy.",
            str(candidates),
        )
