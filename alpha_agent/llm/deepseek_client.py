"""DeepSeek client implemented through the OpenAI-compatible SDK."""

from __future__ import annotations

import json
import os
from typing import Any

from alpha_agent.llm.base import LLMClient


class DeepSeekClient(LLMClient):
    """OpenAI-compatible DeepSeek API wrapper."""

    def __init__(
        self,
        model: str = "deepseek-v4-flash",
        base_url: str = "https://api.deepseek.com",
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> None:
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError(
                "DEEPSEEK_API_KEY is not set. Add it to your environment or run with --mock-llm."
            )
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "The openai package is required for DeepSeek mode. Install project dependencies or run with --mock-llm."
            ) from exc
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response.choices[0].message.content or ""

    def generate_json(self, system_prompt: str, user_prompt: str, schema: dict[str, Any] | None = None) -> Any:
        prompt = user_prompt
        if schema:
            prompt += "\n\nReturn JSON only. Target schema:\n" + json.dumps(schema, ensure_ascii=False)
        text = self.generate_text(system_prompt, prompt)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"LLM did not return valid JSON: {text[:500]}") from exc
