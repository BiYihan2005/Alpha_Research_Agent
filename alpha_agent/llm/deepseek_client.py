"""DeepSeek client through the OpenAI-compatible SDK."""

from __future__ import annotations

import json
import os
from typing import Any

from alpha_agent.llm.base import LLMClient, extract_json


def load_env() -> None:
    """Read a local ``.env`` if python-dotenv is installed (it comes with the ``llm`` extra)."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()


class DeepSeekClient(LLMClient):
    """The key is read from the environment and never logged or stored."""

    def __init__(self, model: str = "deepseek-v4-flash", base_url: str = "https://api.deepseek.com",
                 temperature: float = 0.3, max_tokens: int = 4096, timeout: float = 60) -> None:
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError("没有设置 DEEPSEEK_API_KEY。请写入本地 .env，或改用离线模式。")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("真实模型模式需要 openai 包：pip install -e '.[llm]'") from exc
        self.label = f"模型 {model}"
        self.model, self.temperature, self.max_tokens = model, temperature, max_tokens
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=1)

    def generate_json(self, task: str, system_prompt: str, payload: dict) -> Any:
        response = self.client.chat.completions.create(
            model=self.model, temperature=self.temperature, max_tokens=self.max_tokens,
            messages=[{"role": "system", "content": system_prompt},
                      {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        )
        return extract_json(response.choices[0].message.content or "")
