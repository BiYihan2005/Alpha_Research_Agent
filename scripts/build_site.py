#!/usr/bin/env python
"""Build the public site: the same page, with the same Python package inside.

    python scripts/build_site.py                       # writes dist/
    python scripts/build_site.py --pyodide-dir DIR     # serve Pyodide from the site itself

There is no server behind the result. The browser runs ``engine.zip`` with Pyodide.
``data/snapshot.json`` holds precomputed results, including archived runs from
the same engine. No model or market connection is needed for this build.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_agent.service import EXAMPLES, ResearchService

CDN = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/"
QUESTION = EXAMPLES[0]["question"]
REAL = ROOT / "examples" / "real-crypto.json"  # Written by scripts/real_example.py.
CHINA = {"cn-rebound": 1, "cn-stall": 0, "cn-vol": 2}
QUOTES = {"600519.SH": "贵州茅台", "600036.SH": "招商银行", "601318.SH": "中国平安"}
DEMOS = {
    "demo-stall": {"question": QUESTION, "dataset": "stall"},
    "demo-null": {"question": QUESTION, "dataset": "null"},
    "demo-break": {"question": QUESTION, "dataset": "break"},
    "demo-mock": {"question": "价涨量缩的股票，未来 5 日会跑输吗？", "dataset": "stall", "mode": "mock"},
    "demo-us8": {"question": QUESTION, "dataset": "us8"},
}


def finish(service: ResearchService, request: dict) -> dict:
    plan = service.call("plan", request)
    record = service.call("start", {"plan": plan})
    while record.get("status") == "running":
        record = service.call("step", {"run_id": record["run_id"]})
    if record.get("status") != "done":
        raise RuntimeError(f"example did not finish: {request} {record.get('error') or plan.get('error')}")
    return record


def sample_quotes(service: ResearchService) -> list[dict]:
    """Last 90 sessions of the bundled cn30 panel, in chronological order."""
    panel = service.load("cn30").panel
    quotes = []
    for asset, name in QUOTES.items():
        frame = panel.xs(asset, level="asset")[["open", "high", "low", "close"]].tail(90)
        bars = [[f"{day:%Y-%m-%d}", *prices] for day, *prices in frame.itertuples(name=None)]
        quotes.append({"asset": asset, "name": name, "bars": bars})
    return quotes


def make_snapshot() -> dict:
    """A read-only catalogue, separate from the user's experiments and trial counts."""
    history, runs, reports = [], {}, {}
    service = ResearchService(runtime="预计算示例")

    def add(run_id: str, record: dict, summary: dict, markdown: str) -> None:
        history.append({**summary, "run_id": run_id, "stored": True})
        runs[run_id] = {**record, "run_id": run_id, "stored": True}
        title, _, body = markdown.replace(record["run_id"], run_id).partition("\n")
        reports[run_id] = {"run_id": run_id, "stored": True,
                           "markdown": f"{title}\n\n> 预计算示例，独立首轮检验。未计入你的实验记录。\n{body}"}

    def compute(run_id: str, request: dict) -> None:
        # Share immutable prices only. Each question must start with an empty database.
        part = ResearchService(runtime=service.runtime)
        part.datasets = service.datasets
        try:
            record = finish(part, request)
            report = part.call("report", {"run_id": record["run_id"]})
            add(run_id, record, part.call("history")["runs"][0], report["markdown"])
        finally:
            part.store.close()

    try:
        for run_id, index in CHINA.items():
            compute(run_id, {"question": EXAMPLES[index]["question"], "dataset": "cn30"})
        for example in json.loads(REAL.read_text(encoding="utf-8")):
            add(example["record"]["run_id"], example["record"], example["history"], example["markdown"])
        for run_id, request in DEMOS.items():
            compute(run_id, request)
        return {"status": service.call("status"), "history": {"runs": history},
                "runs": runs, "reports": reports, "quotes": sample_quotes(service)}
    finally:
        service.store.close()


def engine_zip(target: Path) -> None:
    files = [p for p in (ROOT / "alpha_agent").rglob("*") if p.suffix in (".py", ".md", ".sql", ".json")]
    files += sorted((ROOT / "data_sample").glob("*.csv"))
    files += [ROOT / "data_sample" / "cn30.md", ROOT / "data_sample" / "README.md"]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            # Fixed timestamp: the same source gives the same file.
            entry = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2020, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())


def stamp(out: Path) -> str:
    """Add ``?v=`` to every address the page loads, so a browser never mixes files from two releases."""
    parts = [p for p in sorted(out.rglob("*")) if p.is_file() and "pyodide/" not in p.as_posix()]
    version = hashlib.sha256(b"".join(p.read_bytes() for p in parts)).hexdigest()[:8]
    for path in [out / "index.html", *out.glob("*.js")]:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r'((?:from |import |href=|src=)"(?:\./)?[\w-]+\.(?:js|css))"', rf'\1?v={version}"', text)
        text = re.sub(r'(\((?:"worker\.js|"engine\.zip|"data/snapshot\.json))"', rf'\1?v={version}"', text)
        path.write_text(text, encoding="utf-8")
    return version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", default=str(ROOT / "dist"))
    parser.add_argument("--pyodide-dir", help="folder with a Pyodide 0.29.3 distribution incl. numpy, pandas and sqlite3 packages")
    args = parser.parse_args()
    out = Path(args.output)
    if out.exists() and not (out / "engine.zip").exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty and was not made by this script.")
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(ROOT / "web", out)
    page = out / "index.html"
    page.write_text(page.read_text(encoding="utf-8").replace('<html lang="zh-CN">', '<html lang="zh-CN" data-static>'), encoding="utf-8")
    (out / "data").mkdir(exist_ok=True)
    (out / "data" / "snapshot.json").write_text(json.dumps(make_snapshot(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    engine_zip(out / "engine.zip")
    if args.pyodide_dir:
        shutil.copytree(args.pyodide_dir, out / "pyodide")
        worker = out / "worker.js"
        worker.write_text(worker.read_text(encoding="utf-8").replace(f'"{CDN}"', 'new URL("pyodide/", location).href'), encoding="utf-8")
        page.write_text(page.read_text(encoding="utf-8").replace(" https://cdn.jsdelivr.net", ""), encoding="utf-8")
    print(f"version {stamp(out)}")
    for path in sorted(p for p in out.rglob("*") if p.is_file() and "pyodide/" not in p.as_posix()):
        print(f"{path.stat().st_size / 1024:8.0f} KB  {path.relative_to(out)}")


if __name__ == "__main__":
    main()
