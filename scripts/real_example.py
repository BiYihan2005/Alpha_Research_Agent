#!/usr/bin/env python
"""Refresh the real-market examples shown when the site opens.

    python scripts/real_example.py

Fetches 30 coins from Binance's public data, runs three questions and writes the
finished records to examples/real-crypto.json. Prices are not stored there.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_agent.service import EXAMPLES, ResearchService

TARGET = ROOT / "examples" / "real-crypto.json"


def main() -> None:
    source = ResearchService(runtime="本机 Python，结果已保存")
    about = next(m for m in source.call("status")["markets"] if m["id"] == "binance")
    reply = source.call("market_start", {"provider": "binance", "symbols": " ".join(about["symbols"]), "start": about["start"], "end": about["end"]})
    while reply.get("status") == "running":
        print(f"{reply['done']} / {reply['total']}", flush=True)
        time.sleep(reply["wait"])
        reply = source.call("market_step")
    if "error" in reply or reply["failed"]:
        raise SystemExit(f"Not saved. {reply.get('error') or reply['failed']}")
    examples = []
    for i, example in enumerate(EXAMPLES):
        service = ResearchService(runtime=source.runtime)  # Each starts from an empty memory.
        service.datasets = source.datasets
        record = service.call("start", {"plan": service.call("plan", {"question": example["question"], "dataset": "api-binance"})})
        while record.get("status") == "running":
            record = service.call("step", {"run_id": record["run_id"]})
        old, new = record["run_id"], f"real-{i + 1}"
        part = {"record": record, "history": service.call("history")["runs"][0], "markdown": service.call("report", {"run_id": old})["markdown"]}
        examples.append(json.loads(json.dumps(part).replace(old, new)))
        print(example["question"], "->", record["conclusion"]["title"])
    TARGET.write_text(json.dumps(examples, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
