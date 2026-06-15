"""Feishu/Lark CLI integration."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def publish_markdown_report(report_path: str | Path, title: str) -> dict:
    """Publish a Markdown report through lark-cli if available."""
    path = Path(report_path)
    if not path.exists():
        return {"ok": False, "error": f"Report not found: {path}"}
    if not shutil.which("lark-cli"):
        return {"ok": False, "error": "lark-cli not found. Install and login first.", "skipped": True}
    cmd = ["lark-cli", "docs", "+create", "--title", title, "--markdown", path.read_text(encoding="utf-8")]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except Exception as exc:  # pragma: no cover - defensive integration boundary
        return {"ok": False, "error": str(exc)}
    return {"ok": result.returncode == 0, "stdout": result.stdout, "stderr": result.stderr}
