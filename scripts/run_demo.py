#!/usr/bin/env python
"""Run a research question from the command line.

    python scripts/run_demo.py                       # built-in example, offline
    python scripts/run_demo.py --rounds 3            # follow the suggested next steps
    python scripts/run_demo.py --mock-llm            # fixed replies in place of a model
    python scripts/run_demo.py --llm --dataset us8   # real model, with your own LLM_API_KEY
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_agent.data.quality import DataQualityError
from alpha_agent.datasets.library import BUILT_IN, make_dataset
from alpha_agent.llm.base import LLMOutputError
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.research.diagnose import STATUS
from alpha_agent.service import EXAMPLES, ResearchService

# Steps that may be followed without asking. Reversing the expected direction after
# seeing a result is not one of them: that decision belongs to a person.
AUTO_STEPS = ("simplify", "window", "null", "break")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--goal", "--question", default=EXAMPLES[0]["question"], help="research question, in Chinese")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--mock-llm", action="store_true", help="fixed hand-written replies, no network")
    source.add_argument("--llm", action="store_true", help="real model through your own LLM_API_KEY")
    source.add_argument("--formula", help="test one formula of your own")
    parser.add_argument("--dataset", choices=list(BUILT_IN), default="stall")
    parser.add_argument("--input-csv", help="your own daily prices: date,asset,open,high,low,close,volume")
    parser.add_argument("--ticker", nargs="+", help="download these symbols with yfinance")
    parser.add_argument("--start-date", default="2023-01-01")
    parser.add_argument("--end-date")
    parser.add_argument("--outcome", choices=["higher", "lower"], help="expected direction, if the question leaves it open")
    parser.add_argument("--horizon", type=int, choices=[1, 5, 10, 20])
    parser.add_argument("--lookback", type=int)
    parser.add_argument("--site-source", help="name of a topic source from sites_55.json, passed to the model as a hint")
    parser.add_argument("--rounds", type=int, default=1, help="follow suggested next steps for up to N rounds")
    parser.add_argument("--db", default="alpha_agent.db")
    parser.add_argument("--report", default="reports/latest_report.md")
    parser.add_argument("--feishu", action="store_true", help="also publish the report with a configured lark-cli")
    return parser.parse_args()


def build_service(args: argparse.Namespace) -> ResearchService:
    llm = None
    if args.llm:
        from alpha_agent.llm.chat_client import from_environment

        llm = from_environment()
    return ResearchService(ExperimentStore(args.db), llm, runtime="命令行")


def choose_dataset(service: ResearchService, args: argparse.Namespace) -> str:
    if args.input_csv:
        path = Path(args.input_csv)
        info = {"name": f"自带数据：{path.name}", "kind": "user", "about": "由用户提供的日频数据。", "caution": "来源、复权方式和是否包含退市股票由提供者负责。"}
        service.add_dataset(make_dataset("user", path, info))
        return "user"
    if args.ticker:
        from alpha_agent.datasets.yahoo import download

        raw = download(args.ticker, args.start_date, args.end_date)
        info = {"name": f"yfinance：{len(args.ticker)} 个标的", "kind": "public", "about": "通过 yfinance 下载的日频数据，价格已复权。",
                "caution": "标的由你事后挑选，存在幸存者偏差。使用时请遵守数据来源条款。", "source": "Yahoo Finance（经 yfinance）"}
        service.add_dataset(make_dataset("yfinance", raw, info))
        return "yfinance"
    return args.dataset


def check(reply: dict) -> dict:
    if "error" in reply:
        raise SystemExit(f"未执行：{reply['error']}")
    return reply


def run_round(service: ResearchService, request: dict) -> dict:
    plan = check(service.call("plan", request))
    if plan["status"] != "ready":
        item = plan["choices"][0]
        raise SystemExit(f"需要先确认：{item['question']}{item['why']}\n请加上 --outcome higher（跑赢）或 --outcome lower（跑输）。")
    print(f"\n假设  {plan['hypothesis']['statement']}")
    for note in plan["notes"]:
        print(f"注意  {note}")
    record, shown = check(service.call("start", {"plan": plan})), 0
    print(f"数据  {record['dataset']['name']}（已尝试 {record['trials']} 个公式）")
    while record["status"] == "running":
        record = check(service.call("step", {"run_id": record["run_id"]}))
        for result in record["results"][shown:]:
            if result["status"] == "pending":
                break
            print(f"  [{STATUS[result['status']]}] {result['title']}  {result['formula']}\n         {result['reason']}")
            shown += 1
    print(f"结论  {record['conclusion']['title']}。{record['conclusion']['text']}")
    return record


def main() -> int:
    args = parse_args()
    try:
        service = build_service(args)
        dataset = choose_dataset(service, args)
    except (DataQualityError, LLMOutputError, RuntimeError) as exc:
        raise SystemExit(f"未执行：{exc}") from exc
    hint = None
    if args.site_source:
        from alpha_agent.inspiration.source_registry import SourceRegistry

        found = SourceRegistry().get(args.site_source)
        if not found:
            raise SystemExit(f"sites_55.json 中没有“{args.site_source}”。")
        hint = f"{found['name']}：{found.get('hint', '')}"
    request = {"question": args.goal, "dataset": dataset, "source_hint": hint, "formula": args.formula,
               "mode": "llm" if args.llm else "mock" if args.mock_llm else "rules",
               "answers": {"outcome": args.outcome, "horizon": args.horizon, "lookback": args.lookback}}
    record = run_round(service, request)
    for _ in range(args.rounds - 1):
        step = next((s for s in record["suggestions"] if s["id"] in AUTO_STEPS and s["patch"]), None)
        if step is None:
            print("\n没有可以自动执行的下一步。改变预期方向或更换数据需要由你决定。")
            break
        print(f"\n下一步  {step['title']}。{step['why']}")
        request = {**request, "formula": None, "mode": "rules", "answers": record["answers"], **step["patch"], "parent_run_id": record["run_id"]}
        record = run_round(service, request)

    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(service.call("report", {"run_id": record["run_id"]})["markdown"], encoding="utf-8")
    print(f"\n报告  {path}\n记录  {args.db}")
    if args.feishu:
        from alpha_agent.integrations.feishu_cli import publish_markdown_report

        print(f"飞书  {publish_markdown_report(path, record['question'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
