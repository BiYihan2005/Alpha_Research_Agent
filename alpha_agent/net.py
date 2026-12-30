"""One HTTP call that works on a computer and inside the browser (Pyodide)."""

from __future__ import annotations

import sys
import urllib.error
import urllib.request


def request(method: str, url: str, headers: dict | None = None, body: str | None = None, timeout: float = 30) -> tuple[int, str]:
    """Return status and text. Status 0 means the service could not be reached."""
    if sys.platform == "emscripten":  # The browser sends it, straight to the service.
        from js import XMLHttpRequest

        call = XMLHttpRequest.new()
        call.open(method, url, False)
        call.timeout = int(timeout * 1000)
        for name, value in (headers or {}).items():
            call.setRequestHeader(name, value)
        try:
            call.send(body)
        except Exception:  # A blocked or failed request surfaces as a JavaScript exception.
            return 0, ""
        return int(call.status), str(call.responseText)
    prepared = urllib.request.Request(url, body.encode() if body is not None else None, {"User-Agent": "AlphaLens", **(headers or {})}, method=method)
    try:
        with urllib.request.urlopen(prepared, timeout=timeout) as reply:
            return reply.status, reply.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return 0, ""
