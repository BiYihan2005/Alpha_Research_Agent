"""Any chat model with an OpenAI-compatible endpoint, called with the user's own key.

The project ships no key and has no shared one. A key lives in this object only: it
is not written to the experiment memory, reports, logs or error messages.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from alpha_agent.llm.base import LLMClient, LLMOutputError, extract_json

# Offered in the page. Model names change often, so only ones used in this project are pre-filled.
PROVIDERS = {
    "deepseek": {"label": "DeepSeek", "base_url": "https://api.deepseek.com", "model": "deepseek-flash"},
    "kimi": {"label": "Kimi", "base_url": "https://api.moonshot.cn/v1", "model": ""},
    "qwen": {"label": "通义千问", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": ""},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "model": ""},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "model": ""},
}
PROBLEMS = {401: "API Key 无效。", 402: "账户余额不足。", 403: "这个 Key 没有使用权限。", 404: "找不到这个模型，请检查模型名称。", 429: "请求过于频繁，或额度已用完。"}


def send(url: str, headers: dict, body: str, timeout: float) -> tuple[int, str]:
    """POST and return status and text. Status 0 means the service could not be reached."""
    if sys.platform == "emscripten":  # Inside Pyodide: the browser sends it, straight to the provider.
        from js import XMLHttpRequest

        request = XMLHttpRequest.new()
        request.open("POST", url, False)
        request.timeout = int(timeout * 1000)
        for name, value in headers.items():
            request.setRequestHeader(name, value)
        try:
            request.send(body)
        except Exception:  # A blocked or failed request surfaces as a JavaScript exception.
            return 0, ""
        return int(request.status), str(request.responseText)
    request = urllib.request.Request(url, body.encode(), headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except (OSError, ValueError):
        return 0, ""


class ChatClient(LLMClient):
    def __init__(self, api_key: str, model: str, base_url: str, timeout: float = 90) -> None:
        if not api_key.isascii() or not api_key.isprintable() or " " in api_key:
            raise LLMOutputError("API Key 含有空格或特殊字符，请重新复制。")
        if not base_url.startswith("https://"):
            raise LLMOutputError("模型地址必须以 https:// 开头。")
        self.label = f"模型 {model}"
        self.model, self.url, self.timeout = model, base_url.rstrip("/") + "/chat/completions", timeout
        self._key = api_key

    def __repr__(self) -> str:
        return f"ChatClient({self.model})"

    def generate_json(self, task: str, system_prompt: str, payload: dict) -> Any:
        body = {"model": self.model, "messages": [{"role": "system", "content": system_prompt},
                                                  {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]}
        status, text = send(self.url, {"Content-Type": "application/json", "Authorization": f"Bearer {self._key}"},
                            json.dumps(body, ensure_ascii=False), self.timeout)
        if status != 200:
            # The provider's own message is not shown: some of them repeat part of the key.
            raise LLMOutputError(f"模型调用失败：{PROBLEMS.get(status) or (f'服务返回错误 {status}。' if status else '连接不上模型服务，请检查网络。')}")
        try:
            content = json.loads(text)["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMOutputError("模型服务返回了无法识别的内容。") from exc
        return extract_json(content or "")


def from_environment(env_file: str = ".env") -> ChatClient:
    """Use LLM_API_KEY, LLM_MODEL and LLM_BASE_URL from the environment or a local ``.env``."""
    values = {}
    if Path(env_file).is_file():
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            name, sign, value = line.partition("=")
            if sign and not name.lstrip().startswith("#"):
                values[name.strip()] = value.strip().strip("\"'")
    values.update({k: v for k, v in os.environ.items() if k.startswith("LLM_")})
    if not values.get("LLM_API_KEY"):
        raise LLMOutputError("没有设置 LLM_API_KEY。请把自己的 Key 写入本机 .env，或改用离线模式。")
    default = PROVIDERS["deepseek"]
    return ChatClient(values["LLM_API_KEY"], values.get("LLM_MODEL") or default["model"], values.get("LLM_BASE_URL") or default["base_url"])
