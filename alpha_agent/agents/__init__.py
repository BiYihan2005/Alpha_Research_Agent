"""Agents that talk to a model. Each one loads its prompt file and checks the reply."""

from __future__ import annotations

from pathlib import Path

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"


def load_prompt(name: str) -> str:
    return (PROMPTS / f"{name}_prompt.md").read_text(encoding="utf-8")
