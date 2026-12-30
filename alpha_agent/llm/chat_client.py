"""Any chat model with an OpenAI-compatible endpoint, called with the user's own key.

The project ships no key and has no shared one. A key lives in this object only: it
is not written to the experiment memory, reports, logs or error messages.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from alpha_agent import net
from alpha_agent.llm.base import LLMClient, LLMOutputError, extract_json

# Offered in the page. Model names change often, so the page reads the current list with the user's key.
PROVIDERS = {
    "deepseek": {"label": "DeepSeek", "base_url": "https://api.deepseek.com", "model": "deepseek-flash", "keys": "https://platform.deepseek.com/api_keys"},
    "kimi": {"label": "Kimi", "base_url": "https://api.moonshot.cn/v1", "model": "", "keys": "https://platform.moonshot.cn/console/api-keys"},
    "qwen": {"label": "通义千问", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "", "keys": "https://bailian.console.aliyun.com/"},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "model": "", "keys": "https://platform.openai.com/api-keys"},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "model": "", "keys": "https://openrouter.ai/settings/keys"},
    "custom": {"label": "其他服务（兼容 OpenAI 格式）", "base_url": "", "model": "", "keys": ""},
}
PROBLEMS = {401: "API Key 无效。", 402: "账户余额不足。", 403: "这个 Key 没有使用权限。", 404: "找不到这个模型，请检查模型名称。", 429: "请求过于频繁，或额度已用完。"}


LOCAL = re.compile(r"http://(localhost|127\.0\.0\.1)(:\d+)?(/|$)")
NOT_CHAT = re.compile(r"embed|rerank|whisper|tts|audio|speech|realtime|image|dall-e|moderation|transcribe|ocr|asr|video|wan\d", re.I)


def send(url: str, headers: dict, body: str, timeout: float) -> tuple[int, str]:
    return net.request("POST", url, headers, body, timeout)


def explain(status: int) -> str:
    """The provider's own message is not shown: some of them repeat part of the key."""
    return f"模型调用失败：{PROBLEMS.get(status) or (f'服务返回错误 {status}。' if status else '连接不上模型服务。请检查网络和地址；在线版还要求该服务允许网页直接访问。')}"


def check_input(api_key: str, base_url: str) -> None:
    if not api_key.isascii() or not api_key.isprintable() or " " in api_key:
        raise LLMOutputError("API Key 含有空格或特殊字符，请重新复制。")
    if not base_url.startswith("https://") and not LOCAL.match(base_url):
        raise LLMOutputError("模型地址必须以 https:// 开头。本机服务可以用 http://localhost。")


def list_models(api_key: str, base_url: str) -> list[str]:
    """GET /models, the listing every OpenAI-compatible service documents."""
    check_input(api_key, base_url)
    status, text = net.request("GET", base_url.rstrip("/") + "/models", {"Authorization": f"Bearer {api_key}"})
    if status != 200:
        raise LLMOutputError("这个服务不提供模型列表，请手动填写模型名称。" if status == 404 else explain(status))
    try:
        names = [str(m["id"]) for m in json.loads(text)["data"]]
    except (ValueError, KeyError, TypeError) as exc:
        raise LLMOutputError("没有读到模型列表，请手动填写模型名称。") from exc
    return sorted(n for n in names if not NOT_CHAT.search(n))[:500]


class ChatClient(LLMClient):
    def __init__(self, api_key: str, model: str, base_url: str, timeout: float = 90) -> None:
        check_input(api_key, base_url)
        self.label = f"模型 {model}"
        self.model, self.url, self.timeout = model, base_url.rstrip("/") + "/chat/completions", timeout
        self._key = api_key

    def __repr__(self) -> str:
        return f"ChatClient({self.model})"

    def ask(self, messages: list[dict]) -> str:
        status, text = send(self.url, {"Content-Type": "application/json", "Authorization": f"Bearer {self._key}"},
                            json.dumps({"model": self.model, "messages": messages}, ensure_ascii=False), self.timeout)
        if status != 200:
            raise LLMOutputError(explain(status))
        try:
            return json.loads(text)["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMOutputError("模型服务返回了无法识别的内容。") from exc

    def check(self) -> None:
        """One tiny real request: proves the key, the model name and the balance together."""
        self.ask([{"role": "user", "content": "只回复 OK"}])

    def generate_json(self, task: str, system_prompt: str, payload: dict) -> Any:
        return extract_json(self.ask([{"role": "system", "content": system_prompt}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]))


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
