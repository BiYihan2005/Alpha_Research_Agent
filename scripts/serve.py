#!/usr/bin/env python
"""Local workbench: static files plus one JSON endpoint, standard library only.

    python scripts/serve.py            # http://127.0.0.1:8765
    python scripts/serve.py --offline  # bundled data or CSV, no external services

It listens on this computer only. There is no login, so do not expose it.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from functools import cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_agent.llm.base import LLMOutputError
from alpha_agent.llm.chat_client import from_environment
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.service import ResearchService
from scripts.build_site import make_snapshot

MAX_BODY = 120_000_000  # A 50 MB CSV, with room for JSON escapes.
LOCAL_METHODS = frozenset({"status", "dataset", "inspect_csv", "upload", "attach", "bars", "selection", "plan", "validate",
                           "start", "step", "history", "get", "report", "window", "next", "export"})


def offline_status(status: dict) -> dict:
    return {**status, "offline": True, "providers": [], "markets": [],
            "sources": [item for item in status["sources"] if item["id"] != "llm"]}


def local_call(service: ResearchService, method: str, params: dict | None) -> dict:
    """Only explicitly local methods are available, even for hand-written API requests."""
    args = params if isinstance(params, dict) else {}
    plan = args.get("plan")
    if (method not in LOCAL_METHODS or args.get("mode") == "llm" or args.get("ask_model")
            or (isinstance(plan, dict) and plan.get("mode") == "llm")):
        return {"error": "离线模式不连接行情或模型接口。请使用内置数据或上传 CSV，并选择规则模板。"}
    result = service.call(method, params)
    return offline_status(result) if method == "status" and "error" not in result else result


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, service: ResearchService, lock: threading.Lock, offline: bool, snapshot, **kwargs) -> None:
        self.service, self.lock = service, lock
        self.offline, self.snapshot = offline, snapshot
        super().__init__(*args, directory=str(ROOT / "web"), **kwargs)

    def local(self) -> bool:
        """Refuse other host names, so a web page cannot reach this server through DNS tricks."""
        port = self.server.server_address[1]
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in allowed and (origin is None or origin.removeprefix("http://") in allowed)

    def reply(self, code: int, body: dict | bytes) -> None:
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.offline:
            self.send_header("Content-Security-Policy", "connect-src 'self'; script-src 'self'")
        super().end_headers()

    def do_GET(self) -> None:
        if not self.local():
            self.reply(403, {"error": "只接受本机访问。"})
        elif self.path.partition("?")[0] == "/data/snapshot.json":
            try:
                data = self.snapshot()
            except Exception as exc:
                self.log_error("examples unavailable: %r", exc)
                return self.reply(503, {"error": "预计算示例加载失败，仍可使用本机引擎。"})
            self.reply(200, data)
        else:
            super().do_GET()

    def do_POST(self) -> None:
        if not self.local() or self.path != "/api":
            return self.reply(403, {"error": "请求被拒绝。"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "只接受 JSON。"})
        try:
            size = int(self.headers.get("Content-Length", 0))
        except ValueError:
            size = -1
        if not 0 < size <= MAX_BODY:
            return self.reply(413, {"error": "请求为空或过大。"})
        try:
            body = json.loads(self.rfile.read(size))
            method, params = body["method"], body.get("params")
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply(400, {"error": "请求格式不正确。"})
        if not isinstance(method, str):
            return self.reply(400, {"error": "方法名称须为字符串。"})
        try:
            with self.lock:  # One user, one database connection.
                result = local_call(self.service, method, params) if self.offline else self.service.call(method, params)
        except Exception as exc:  # Keep serving; the detail goes to the terminal only.
            self.log_error("%s failed: %r", method, exc)
            return self.reply(500, {"error": "计算过程出错，详情见运行服务的终端。"})
        self.reply(200, result)

    def log_message(self, format: str, *args) -> None:
        if "200" not in str(args[1:2]):
            super().log_message(format, *args)


def make_server(service: ResearchService, port: int, *, offline: bool = False) -> ThreadingHTTPServer:
    snapshot_lock = threading.Lock()

    @cache
    def build() -> bytes:
        catalog = make_snapshot()
        if offline:
            catalog["status"] = offline_status(catalog["status"])
        return json.dumps(catalog, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()

    def snapshot() -> bytes:
        with snapshot_lock:
            return build()

    handler = partial(Handler, service=service, lock=threading.Lock(), offline=offline, snapshot=snapshot)
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default="alpha_agent.db")
    parser.add_argument("--offline", action="store_true", help="忽略本机模型配置，禁用所有行情和模型接口")
    args = parser.parse_args()
    llm = None
    if args.offline:
        print("离线模式：不读取模型配置，不连接行情和模型接口。")
    else:
        try:
            llm = from_environment()
            print(f"已从本机环境连接{llm.label}")
        except LLMOutputError:
            print("没有连接模型。可以在页面里填写自己的 API Key，也可以直接使用规则模板。")
    server = make_server(ResearchService(ExperimentStore(args.db), llm), args.port, offline=args.offline)
    print(f"打开 http://127.0.0.1:{args.port}　按 Ctrl+C 结束")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
