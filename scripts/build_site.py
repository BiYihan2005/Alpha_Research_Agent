#!/usr/bin/env python
"""Build the public site: the same page, with the same Python package inside.

    python scripts/build_site.py                       # writes dist/
    python scripts/build_site.py --pyodide-dir DIR     # serve Pyodide from the site itself

There is no server behind the result. The browser runs ``engine.zip`` with Pyodide.
``data/snapshot.json`` holds a few finished runs, so visitors see a result before
the engine has loaded. Every record in it is produced here by the real engine.
"""

from __future__ import annotations

import argparse
import json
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
# Self-tests with known answers, oldest first. The real-market examples go on top.
STORED = [
    {"question": QUESTION, "dataset": "us8"},
    {"question": "价涨量缩的股票，未来 5 日会跑输吗？", "dataset": "stall", "mode": "mock"},
    {"question": QUESTION, "dataset": "break"},
    {"question": QUESTION, "dataset": "null"},
    {"question": QUESTION, "dataset": "stall"},
]


def finish(service: ResearchService, request: dict) -> dict:
    plan = service.call("plan", request)
    record = service.call("start", {"plan": plan})
    while record.get("status") == "running":
        record = service.call("step", {"run_id": record["run_id"]})
    if record.get("status") != "done":
        raise SystemExit(f"example did not finish: {request} {record.get('error') or plan.get('error')}")
    return record


def make_snapshot() -> dict:
    service = ResearchService(runtime="构建网站时预计算")
    records = []
    for request in STORED:
        # Each example starts from an empty memory, so its numbers match a first run elsewhere.
        part = ResearchService(runtime=service.runtime)
        part.datasets = service.datasets
        record = finish(part, request)
        old, new = record["run_id"], f"demo-{'mock' if request.get('mode') else request['dataset']}"  # Stable links.
        records.append((new, json.loads(json.dumps(record).replace(old, new)), part, old))
    history, runs, reports = [], {}, {}
    for new, record, part, old in reversed(records):
        history.append({**part.call("history")["runs"][0], "run_id": new})
        runs[new] = record
        reports[new] = {"run_id": new, "markdown": part.call("report", {"run_id": old})["markdown"].replace(old, new)}
    for example in reversed(json.loads(REAL.read_text(encoding="utf-8"))):
        run_id = example["record"]["run_id"]
        history.insert(0, example["history"])
        runs[run_id], reports[run_id] = example["record"], {"run_id": run_id, "markdown": example["markdown"]}
    return {"status": service.call("status"), "history": {"runs": history}, "runs": runs, "reports": reports}


def engine_zip(target: Path) -> None:
    files = [p for p in (ROOT / "alpha_agent").rglob("*") if p.suffix in (".py", ".md", ".sql", ".json")]
    files += sorted((ROOT / "data_sample").glob("*.csv"))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            # Fixed timestamp: the same source gives the same file.
            entry = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2020, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())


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
    for path in sorted(p for p in out.rglob("*") if p.is_file() and "pyodide/" not in p.as_posix()):
        print(f"{path.stat().st_size / 1024:8.0f} KB  {path.relative_to(out)}")


if __name__ == "__main__":
    main()
