"""Common LLM client interface."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any


class LLMOutputError(ValueError):
    """The model answered, but not in the agreed shape."""


def extract_json(text: str) -> Any:
    """Read JSON from a reply that may be wrapped in a code fence or prose."""
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    body = fenced.group(1) if fenced else text
    starts = [i for i in (body.find("{"), body.find("[")) if i >= 0]
    if not starts:
        raise LLMOutputError("模型没有返回 JSON。")
    try:
        return json.JSONDecoder().raw_decode(body[min(starts):])[0]
    except json.JSONDecodeError as exc:
        raise LLMOutputError("模型返回的 JSON 不完整。") from exc


class LLMClient(ABC):
    """``task`` names the prompt file, so a client never has to guess from text."""

    label = "LLM"

    @abstractmethod
    def generate_json(self, task: str, system_prompt: str, payload: dict) -> Any:
        """Return parsed JSON for one task."""
