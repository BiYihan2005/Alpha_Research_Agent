"""Users bring their own key. The project has none, and never keeps theirs."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import JOINT, ROOT

from alpha_agent.llm import chat_client
from alpha_agent.llm.base import LLMOutputError
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.service import ResearchService

KEY = "test-key-THAT-MUST-NOT-LEAK-0123456789"
LINK = {"provider": "deepseek", "model": "some-model", "api_key": KEY}


@pytest.fixture
def provider(monkeypatch):
    """Stands in for a model service and remembers what was sent to it."""
    sent = []

    def send(url, headers, body, timeout):
        sent.append((url, headers, json.loads(body)))
        reply = [{"name": "idea", "title": "想法", "logic": "l", "formula": JOINT}] if len(sent) > 2 else {"statement": "放量滞涨后跑输。", "outcome": "lower"}
        return 200, json.dumps({"choices": [{"message": {"content": f"```json\n{json.dumps(reply)}\n```"}}]})

    monkeypatch.setattr(chat_client, "send", send)
    return sent


def test_there_is_no_model_until_the_user_connects_one(service):
    assert [s["id"] for s in service.call("status")["sources"]] == ["rules", "mock"]
    assert "API Key" in service.call("plan", {"question": "放量会跌吗", "dataset": "stall", "mode": "llm"})["error"]


def test_key_reaches_only_the_provider(tmp_path, provider, run):
    path = tmp_path / "memory.db"
    service = ResearchService(ExperimentStore(path))
    status = service.call("connect_model", LINK)
    record = run(service, mode="llm")
    more = service.call("next", {"run_id": record["run_id"], "ask_model": True})
    report = service.call("report", {"run_id": record["run_id"]})
    assert record["results"][0]["status"] == "passed"
    assert all(url == "https://api.deepseek.com/chat/completions" and headers["Authorization"] == f"Bearer {KEY}" for url, headers, _ in provider)
    service.store.close()
    seen = json.dumps([status, record, more, report, [body for _, _, body in provider]]) + repr(service.llm) + path.read_bytes().decode("latin1")
    assert KEY not in seen


def test_disconnect_forgets_the_key(service, provider):
    service.call("connect_model", LINK)
    assert [s["id"] for s in service.call("disconnect_model")["sources"]] == ["rules", "mock"]
    assert service.llm is None


@pytest.mark.parametrize("status, words", [(401, "Key 无效"), (402, "余额"), (404, "模型"), (429, "额度"), (500, "500"), (0, "连接不上")])
def test_provider_errors_are_explained_without_the_key(monkeypatch, service, status, words):
    monkeypatch.setattr(chat_client, "send", lambda *a: (status, f"Incorrect API key provided: {KEY}"))
    error = service.call("connect_model", LINK)["error"]
    assert words in error and KEY not in error
    assert service.llm is None


@pytest.mark.parametrize("change", [{"provider": "http://evil.example"}, {"api_key": ""}, {"api_key": "a b"}, {"api_key": "中文"}, {"model": ""}])
def test_unusable_connection_is_refused(service, change):
    assert service.call("connect_model", {**LINK, **change})["error"]
    assert service.llm is None


def test_any_compatible_service_can_be_added(service, provider, monkeypatch):
    own = {**LINK, "provider": "custom", "base_url": "https://relay.example/v1/"}
    assert service.call("connect_model", {**own, "base_url": "http://relay.example/v1"})["error"]
    assert service.call("connect_model", {**own, "base_url": "http://localhost.evil.example/v1"})["error"]
    assert "error" not in service.call("connect_model", {**own, "base_url": "http://localhost:11434/v1"})
    assert "error" not in service.call("connect_model", own)
    assert provider[-1][0] == "https://relay.example/v1/chat/completions"
    listing = json.dumps({"data": [{"id": "b-chat"}, {"id": "text-embedding-3"}, {"id": "a-chat"}]})
    monkeypatch.setattr(chat_client.net, "request", lambda method, url, headers: (200, listing) if url == "https://relay.example/v1/models" else (404, ""))
    assert service.call("list_models", own) == {"models": ["a-chat", "b-chat"]}


def test_request_over_real_http():
    class Echo(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(401 if self.headers["Authorization"] == "bad" else 200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    assert chat_client.send(url, {"Authorization": "ok"}, "你好", 5) == (200, "你好")
    assert chat_client.send(url, {"Authorization": "bad"}, "x", 5)[0] == 401
    server.shutdown()
    server.server_close()
    assert chat_client.send(url, {"Authorization": "ok"}, "x", 2)[0] == 0


def test_environment_file_is_optional(tmp_path, monkeypatch):
    for name in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(LLMOutputError):
        chat_client.from_environment(str(tmp_path / "none"))
    (tmp_path / ".env").write_text(f"# note\nLLM_API_KEY='{KEY}'\nLLM_MODEL=m\n", encoding="utf-8")
    assert chat_client.from_environment(str(tmp_path / ".env")).label == "模型 m"


def test_repository_contains_no_key():
    pattern = re.compile(r"sk-[A-Za-z0-9_-]{16,}|(?:API_KEY|TOKEN|SECRET)[ \t]*=[ \t]*[\"']?[A-Za-z0-9_-]{16,}")
    for path in ROOT.rglob("*"):
        parts = path.relative_to(ROOT).parts
        if path.is_file() and path.suffix in (".py", ".js", ".html", ".md", ".json", ".toml", ".yml", ".example") and not {".git", ".venv", "venv", "dist"} & set(parts):
            assert not pattern.search(path.read_text(encoding="utf-8")), path
