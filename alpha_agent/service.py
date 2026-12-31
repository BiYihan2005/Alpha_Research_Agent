"""One entry point for every front end.

The CLI, the local HTTP server and the browser build (Pyodide) all call
``ResearchService.call(method, params)`` and get the same JSON. There is no second
implementation of any calculation.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from datetime import date, timedelta

import numpy as np

from alpha_agent.data.quality import DataQualityError
from alpha_agent.datasets import market
from alpha_agent.datasets.fields import describe
from alpha_agent.datasets.columns import LABELS, TableError, apply, inspect
from alpha_agent.datasets.library import BUILT_IN, Dataset, attach, load_builtin, make_dataset
from alpha_agent.dsl.operator_registry import list_operators
from alpha_agent.dsl.parser import canonical_formula
from alpha_agent.dsl.validator import FormulaError, parse_formula, validate_formula
from alpha_agent.evaluation.protocol import ENGINE_VERSION, ComputeError, EvalSpec, evaluate, factor_values, label_matrix
from alpha_agent.evaluation.regression import NEUTRAL
from alpha_agent.llm.base import LLMClient, LLMOutputError
from alpha_agent.llm.chat_client import PROVIDERS, ChatClient, list_models
from alpha_agent.llm.mock_client import MockLLMClient
from alpha_agent.memory.store import ExperimentStore, now
from alpha_agent.research.handbook import OPERATORS, handbook
from alpha_agent.research.diagnose import conclude, reason, stages, suggest
from alpha_agent.research.planner import LLMPlanner, PlanError, RulePlanner, choice, manual_plan
from alpha_agent.research.report import render_report

EXAMPLES = [
    {"question": "短期交易量突然增加而股价上涨乏力时，未来五日收益是否可能反转？", "dataset": "stall"},
    {"question": "跌幅较大的股票，未来 5 日会跑赢其他股票吗？", "dataset": "us8"},
    {"question": "波动较小的股票，未来 5 日会跑赢其他股票吗？", "dataset": "us8"},
]


MAX_CSV = 50_000_000


class RequestError(ValueError):
    """The caller sent something unusable. The message is safe to show."""


def clean(value):
    """Make a value JSON-safe: no NaN, no numpy types, no needless digits."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, (float, np.floating)):
        return round(float(value), 8) if math.isfinite(value) else None
    return value.item() if isinstance(value, np.generic) else value


def rename(value, noun: str):
    """The templates say “股票”. Other markets get their own word."""
    if noun == "股票":
        return value
    if isinstance(value, dict):
        return {k: rename(v, noun) for k, v in value.items()}
    if isinstance(value, list):
        return [rename(v, noun) for v in value]
    return re.sub(r"[只支]股票", f"个{noun}", value).replace("股票", noun) if isinstance(value, str) else value


def text(params: dict, key: str, limit: int, required: bool = True) -> str:
    value = params.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise RequestError(f"缺少 {key}。")
    if len(value) > limit:
        raise RequestError(f"{key} 不能超过 {limit} 个字符。")
    return value.strip()


# A neutralised factor is a different factor: it counts as its own attempt.
TAG = " @ 中性化:"
NEUTRAL_SETS = {"none": ((), "不处理"), "industry": (("industry",), "行业"), "size": (("size",), "市值"), "both": (("industry", "size"), "行业和市值")}


def tagged(canonical: str, neutral: tuple[str, ...]) -> str:
    return canonical + TAG + "+".join(neutral) if neutral else canonical


def neutral_choice(selected, fields: list[str]) -> dict:
    """Which exposures to remove before ranking. Only what the data can support is offered."""
    usable = [k for k, (parts, _) in NEUTRAL_SETS.items() if all(NEUTRAL[p][1] in fields for p in parts)]
    if selected not in NEUTRAL_SETS:
        raise RequestError("中性化选项无效。")
    why = ("每日用因子排名对所选变量作横截面回归，以残差代替原因子，再进行全部检验。中性化前后按两个公式计数。" if len(usable) > 1 else
           "该数据不含行业和市值字段，无法进行中性化。可通过 Tushare Pro 获取，或导入包含这两列的文件。")
    return choice("neutral", "是否剔除行业或市值对因子的影响？", why, [(k, NEUTRAL_SETS[k][1]) for k in usable], selected if selected in usable else "none")


class ResearchService:
    def __init__(self, store: ExperimentStore | None = None, llm: LLMClient | None = None, runtime: str = "本地后端") -> None:
        self.store = store or ExperimentStore(":memory:")
        self.llm = llm
        self.runtime = runtime
        self.datasets: dict[str, Dataset] = {}
        self.active: dict[str, dict] = {}
        self.market_keys: dict[str, str] = {}
        self.download: market.Download | None = None

    METHODS = ("status", "connect_model", "disconnect_model", "list_models", "market_start", "market_step", "market_forget", "export", "dataset", "inspect_csv", "upload", "attach", "bars", "selection", "plan", "validate", "start", "step", "history", "get", "report", "window", "next")

    def call(self, method: str, params: dict | None = None) -> dict:
        """Dispatch one request. Expected problems come back as ``{"error": ...}``."""
        if method not in self.METHODS:
            return {"error": f"不支持的请求：{method}"}
        try:
            if params is not None and not isinstance(params, dict):
                raise RequestError("请求参数格式不正确。")
            return clean(getattr(self, method)(params or {}))
        except (RequestError, TableError, market.MarketError, PlanError, FormulaError, LLMOutputError, DataQualityError) as exc:
            return {"error": str(exc)}

    def call_json(self, method: str, body: str) -> str:
        return json.dumps(self.call(method, json.loads(body or "{}")), ensure_ascii=False)

    # -- data ---------------------------------------------------------------
    def add_dataset(self, dataset: Dataset) -> None:
        self.datasets[dataset.id] = dataset

    def load(self, dataset_id) -> Dataset:
        if not isinstance(dataset_id, str) or dataset_id not in self.datasets and dataset_id not in BUILT_IN:
            raise RequestError("这份行情只保存在当时的页面里，请在“行情接口”重新获取。" if str(dataset_id).startswith(("api-", "user")) else "没有这份数据。")
        if dataset_id not in self.datasets:
            self.datasets[dataset_id] = load_builtin(dataset_id)
        return self.datasets[dataset_id]

    def status(self, _params: dict) -> dict:
        extra = [{"id": d.id, **d.info, "start": f"{d.dates[0]:%Y-%m-%d}", "end": f"{d.dates[-1]:%Y-%m-%d}"} for d in self.datasets.values() if d.id not in BUILT_IN]
        return {
            "engine": ENGINE_VERSION, "runtime": self.runtime, "sources": [{"id": "rules", "label": "规则模板", "about": "不使用模型。按关键词识别量、价、波动，套用固定模板。"},
                        {"id": "mock", "label": MockLLMClient.label, "about": "手写的固定回复，用来演示模型接入后的流程，包括一条故意写错的公式。不读取你的问题。"}]
            + ([{"id": "llm", "label": self.llm.label, "about": "由模型提出假设和公式，仍由同一套代码校验和评估。"}] if self.llm else []),
            "providers": [{"id": k, "label": p["label"], "model": p["model"], "keys": p["keys"]} for k, p in PROVIDERS.items()],
            "markets": [{"id": k, **p, "connected": k in self.market_keys, "start": f"{market.today() - timedelta(days=p['days'])}", "end": f"{market.today() - timedelta(days=1)}"}
                        for k, p in market.PROVIDERS.items()], "examples": EXAMPLES,
            "datasets": extra + [{"id": k, **{f: v for f, v in info.items() if f != "file"}} for k, info in BUILT_IN.items()],
            "operators": [{"signature": s.signature, "about": OPERATORS[s.name], "category": s.category} for s in list_operators(implemented=True)],
            "handbook": handbook(),
            "spec": EvalSpec().to_dict(),
        }

    def connect_model(self, params: dict) -> dict:
        """Use the caller's own key. It stays in memory and is never part of a record."""
        client = ChatClient(text(params, "api_key", 400), text(params, "model", 100), self.model_url(params))
        client.check()
        self.llm = client
        return self.status({})

    def list_models(self, params: dict) -> dict:
        return {"models": list_models(text(params, "api_key", 400), self.model_url(params))}

    @staticmethod
    def model_url(params: dict) -> str:
        provider = PROVIDERS.get(str(params.get("provider")))
        if provider is None:
            raise RequestError("不支持这个模型服务商。")
        return provider["base_url"] or text(params, "base_url", 200)

    def disconnect_model(self, _params: dict) -> dict:
        self.llm = None
        return self.status({})

    # -- market data ---------------------------------------------------------
    def market_start(self, params: dict) -> dict:
        """Prepare a download. The key is kept in memory until ``market_forget`` or the process ends."""
        provider = params.get("provider")
        if provider not in market.PROVIDERS:
            raise RequestError("不支持这个行情服务。")
        about = market.PROVIDERS[provider]
        if not about["browser"] and self.runtime.startswith("浏览器"):
            raise RequestError(f"{about['label']} 不允许网页直接访问，请在本机版使用。")
        key = text(params, "api_key", 400, required=False) or self.market_keys.get(provider, "")
        if about["key"] and not key:
            raise RequestError(f"请填写你自己的 {about['label']} Key。")
        if key and (not key.isascii() or not key.isprintable() or " " in key):
            raise RequestError("API Key 含有空格或特殊字符，请重新复制。")
        index = params.get("index") or None
        if index is not None and index not in {i["id"] for i in about.get("indexes", [])}:
            raise RequestError("不支持该指数。")
        symbols = [] if index else market.clean_symbols(provider, text(params, "symbols", 10_000))
        try:
            start, end = date.fromisoformat(text(params, "start", 10)), date.fromisoformat(text(params, "end", 10))
        except ValueError as exc:
            raise RequestError("日期格式不正确。") from exc
        end = min(end, market.today() - timedelta(days=1))
        if not 180 <= (end - start).days <= 3660:
            raise RequestError("时间范围需要在半年到十年之间。")
        self.download = market.Download(provider, key, symbols, start, end, index=index, extras=bool(params.get("extras")) and provider == "tushare")
        return self.progress(self.download)

    @staticmethod
    def progress(job: market.Download, wait: float = 0) -> dict:
        return {"status": "running", "done": job.position, "total": job.total, "failed": job.failed, "wait": round(wait), "symbol": job.current}

    def market_step(self, _params: dict) -> dict:
        """Fetch one code. When all are done, the prices become a normal dataset."""
        job = self.download
        if job is None:
            raise RequestError("没有正在进行的下载。")
        try:
            wait = job.step()
            if job._key and job.frames:  # Only a key that has worked is remembered.
                self.market_keys[job.provider] = job._key
            reply = self.progress(job, wait)
            if not job.done:
                return reply
            raw, info = job.result()
            data = make_dataset(f"api-{job.provider}", raw, info)
        except (market.MarketError, DataQualityError) as exc:
            self.download = None
            if getattr(exc, "kind", "") == "auth":
                self.market_keys.pop(job.provider, None)
            raise
        self.download = None
        self.add_dataset(data)
        return {**reply, "status": "done", "dataset": data.summary()}

    def market_forget(self, params: dict) -> dict:
        self.market_keys.pop(params.get("provider") if isinstance(params.get("provider"), str) else "", None)
        self.download = None
        return self.status({})

    def export(self, params: dict) -> dict:
        """The user's own download as CSV, so it need not be fetched twice."""
        data = self.load(params.get("dataset"))
        if data.info["kind"] != "api":
            raise RequestError("只有通过行情接口取得的数据可以导出。")
        columns = ["open", "high", "low", "close", "volume", "amount", "vwap"]
        columns += [c for c in ("market_cap", "industry") if c in data.panel and data.panel[c].notna().any()]
        rows = data.panel[columns].dropna(subset=columns[:5]).reset_index()
        rows["date"] = rows["date"].dt.strftime("%Y-%m-%d")
        return {"name": f"{data.id}-{rows['date'].iloc[-1]}.csv", "csv": rows.to_csv(index=False, float_format="%.10g")}

    def dataset(self, params: dict) -> dict:
        data = self.load(params.get("dataset"))
        summary = data.summary()
        return {**summary, "asset_names": data.assets, "field_notes": describe(summary["fields"], data.extra)}

    @staticmethod
    def table(params: dict) -> tuple[str, str, dict | None]:
        body, columns = params.get("csv"), params.get("columns")
        if not isinstance(body, str) or not body.strip():
            raise RequestError("文件是空的。")
        if len(body) > MAX_CSV:
            raise RequestError(f"文件不能超过 {MAX_CSV // 1_000_000} MB。可按股票池或日期拆分后再导入。")
        if columns is not None and not (isinstance(columns, dict) and all(isinstance(v, str) for v in columns.values())):
            raise RequestError("列设置格式不正确。")
        return body, text(params, "name", 80, required=False) or "自带数据", columns

    def inspect_csv(self, params: dict) -> dict:
        """Read the head of a file and propose what each column means. Nothing is loaded yet."""
        return inspect(self.table(params)[0])

    def upload(self, params: dict) -> dict:
        """Load a CSV the user picked. It stays in this process and is not written to disk."""
        body, name, columns = self.table(params)
        raw, extra, notes = apply(body, columns)
        info = {"name": f"自带数据：{name}", "kind": "user", "about": "由用户提供的日频行情。" + (f"含附加字段：{'、'.join(extra.values())}。" if extra else ""),
                "caution": "来源、复权方式和是否包含退市股票由用户负责。系统仅检查格式和明显错误。", "extra": extra}
        data = make_dataset("user", raw, info)
        data.checks[:0] = notes
        self.add_dataset(data)
        return self.dataset({"dataset": "user"})

    def attach(self, params: dict) -> dict:
        """Join a file of daily observations (posts, valuations, ...) to prices that are already loaded."""
        body, name, columns = self.table(params)
        base = self.load(params.get("dataset"))
        rows, extra, notes = apply(body, columns)
        traits = [c for c in ("market_cap", "industry") if c in rows]
        rows = rows[["date", "asset", *extra, *traits]]
        if not extra and not traits:
            raise RequestError("没有可以附加的列。请至少将一列设为市值、行业、发帖数、正负面帖子数或自定义字段。")
        merged = f"user-{base.id.removeprefix('user-')}"
        short = re.sub(r"^(真实行情|自带数据|合成市场 \w)：", "", base.info["name"]).partition(" + ")[0]
        info = {**base.info, "id": merged, "name": f"自带数据：{short} + {name}", "kind": "user",
                "about": f"行情为“{short}”，附加字段为{'、'.join([*{**base.extra, **extra}.values(), *(LABELS[c] for c in traits)])}。",
                "caution": f"{base.info.get('caution', '')}附加字段由用户提供，日期应为当时能够获知该数据的日期。"}
        self.add_dataset(attach(base, rows, extra, info, counts=params.get("how") != "last", checks=notes))
        return self.dataset({"dataset": merged})

    def bars(self, params: dict) -> dict:
        data = self.load(params.get("dataset"))
        asset = params.get("asset") or data.assets[0]
        if asset not in data.assets:
            raise RequestError("没有这个标的。")
        frame = data.panel.xs(asset, level="asset")
        return {"asset": asset, "dates": [f"{d:%Y-%m-%d}" for d in frame.index],
                **{c: frame[c].round(4).tolist() for c in ("open", "high", "low", "close", "volume")}}

    def selection(self, params: dict) -> dict:
        """Describe a region the user marked on a price chart and draft a question from it."""
        data = self.load(params.get("dataset"))
        asset = params.get("asset")
        dates = [f"{d:%Y-%m-%d}" for d in data.dates]
        if asset not in data.assets or params.get("start") not in dates or params.get("end") not in dates:
            raise RequestError("选区无效，请重新拖选。")
        a, b = dates.index(params["start"]), dates.index(params["end"])
        if b <= a:
            raise RequestError("请至少选中两个交易日。")
        close = data.panel["close"].unstack("asset")
        volume = data.panel["volume"].unstack("asset")
        change = close.iloc[b] / close.iloc[a] - 1
        gain = float(change[asset])
        percentile = float(change.rank(pct=True)[asset])
        before = volume[asset].iloc[max(0, a - 20) : a]
        ratio = float(volume[asset].iloc[a : b + 1].mean() / before.mean()) if len(before) >= 5 else math.nan
        if not math.isfinite(gain):
            raise RequestError("选区首尾缺少价格，请换一段。")
        crowd = "放量" if ratio > 1.25 else "缩量" if ratio < 0.8 else ""
        move = "上涨" if percentile > 0.65 and gain > 0 else "下跌" if percentile < 0.35 and gain < 0 else "涨不动"
        noun = data.info.get("noun", "股票")
        facts = [f"{asset}，{dates[a]} 至 {dates[b]}，{b - a + 1} 个交易日。",
                 f"收盘价变化 {gain:+.1%}，在 {int(change.notna().sum())} 个标的中强于 {max(percentile - 1 / len(change), 0):.0%}。",
                 f"日均成交量是此前 20 日的 {ratio:.2f} 倍。" if math.isfinite(ratio) else "选区之前不足 5 日，无法比较成交量。"]
        # N closing prices span N - 1 return intervals. Keep the observed price
        # window in the prompt where supported, leaving the forecast direction open.
        window = b - a
        observed = f"过去 {window} 日" if 2 <= window <= 60 else ""
        note = ("已带入价格回看期。成交量比较按方案中的公式执行。" if observed else
                "选区超出 2 至 60 日的回看范围，方案默认按 5 日回看，请另选窗口。")
        return {"facts": facts, "question": f"像 {asset} 这段走势一样，{observed}{crowd}{move}的{noun}，未来 5 日相对其他{noun}会怎样？",
                "note": f"{note}这段走势只用于提出问题，检验会观察整组标的。"}

    # -- plan ---------------------------------------------------------------
    def plan(self, params: dict) -> dict:
        question = text(params, "question", 300)
        data = self.load(params.get("dataset"))
        answers = params.get("answers") or {}
        if not isinstance(answers, dict) or answers.get("outcome") not in (None, "higher", "lower"):
            raise RequestError("方案选项格式不正确。")
        try:
            neutral = answers.pop("neutral", None) or "none"
            answers = {k: (v if k == "outcome" or v == "6-20" and k == "horizon" else int(v)) for k, v in answers.items()
                       if k in ("outcome", "horizon", "lookback", "volume_base") and v not in (None, "")}
        except (TypeError, ValueError) as exc:
            raise RequestError("方案选项必须是数字。") from exc
        mode = params.get("mode", "rules")
        formula = text(params, "formula", 1000, required=False)
        if formula:
            controls = params.get("controls") or {}
            if not isinstance(controls, dict) or len(controls) > 3 or not all(isinstance(v, str) for v in controls.values()):
                raise RequestError("控制因子格式不正确，最多 3 个。")
            for item in controls.values():
                parse_formula(item, data.extra)
            plan = manual_plan(question, answers, formula, text(params, "title", 40, required=False), logic=text(params, "logic", 300, required=False), controls=controls)
        elif mode in ("mock", "llm"):
            llm = self.llm if mode == "llm" else MockLLMClient()
            if llm is None:
                raise RequestError("还没有连接模型。请先填写你自己的 API Key，或改用规则模板。")
            plan = LLMPlanner(llm).plan(question, answers, fields=data.summary()["fields"], related=self.store.recent(data.fingerprint), hint=params.get("source_hint"), extra=data.extra)
            if mode == "mock":
                plan["notes"].append("这是手写的固定输入，不读取你的问题，始终检验“价涨量缩”这一组公式。")
        elif mode == "rules":
            plan = RulePlanner().plan(question, answers)
        else:
            raise RequestError("不支持的候选来源。")
        plan["choices"].append(neutral_choice(neutral, data.summary()["fields"]))
        noun = data.info.get("noun", "股票")
        for part in ("hypothesis", "choices", "notes", "candidates"):
            if part in plan:
                plan[part] = rename(plan[part], noun)
        plan["dataset"], plan["mode"], plan["parent_run_id"] = data.id, mode, params.get("parent_run_id")
        for item in plan["candidates"]:
            item["validation"] = validate_formula(item["formula"], data.extra)
        legal = [c["formula"] for c in plan["candidates"] if c["validation"]["ok"] and c["role"] == "candidate"]
        plan["related"] = self.store.related(legal) if legal else []
        plan["tried"] = len(self.store.tried(data.fingerprint, plan["horizon"]))
        return plan

    def validate(self, params: dict) -> dict:
        extra = self.load(params["dataset"]).extra if params.get("dataset") else ()
        return validate_formula(text(params, "formula", 1000), extra)

    # -- run ----------------------------------------------------------------
    def start(self, params: dict) -> dict:
        """Register a confirmed plan. Nothing is computed until ``step``."""
        plan = params.get("plan")
        if not isinstance(plan, dict) or plan.get("status") != "ready" or not isinstance(plan.get("hypothesis"), dict):
            raise RequestError("研究方案还没有确认完整。")
        data = self.load(plan.get("dataset"))
        answers = {c["key"]: c["selected"] for c in plan.get("choices") or [] if isinstance(c, dict) and "key" in c and isinstance(c.get("options"), list)}
        if answers.get("outcome") not in ("higher", "lower"):
            raise RequestError("请先确认预期方向。")
        direction = 1 if answers["outcome"] == "higher" else -1
        try:
            spec = EvalSpec(horizon=int(plan.get("horizon", 5)), skip=int(plan.get("skip") or 0), neutral=NEUTRAL_SETS[answers.get("neutral") or "none"][0])
        except KeyError as exc:
            raise RequestError("中性化选项无效。") from exc
        except (TypeError, ValueError) as exc:
            raise RequestError(str(exc)) from exc
        items = plan.get("candidates")
        if not isinstance(items, list) or not 1 <= len(items) <= 10:
            raise RequestError("每轮需要 1 到 10 个候选。")
        results, legal = [], set()
        for i, item in enumerate(items):
            if not isinstance(item, dict) or not isinstance(item.get("controls") or {}, dict):
                raise RequestError("候选格式不正确。")
            formula = text(item, "formula", 1000)
            role = "control" if item.get("role") == "control" else "candidate"
            check = validate_formula(formula, data.extra)
            entry = {
                "name": re.sub(r"\W+", "_", str(item.get("name") or f"c{i + 1}"))[:40], "title": str(item.get("title") or f"候选 {i + 1}")[:40],
                "formula": formula, "logic": str(item.get("logic") or "")[:300], "role": role, "direction": direction,
                "controls": {str(k)[:20]: str(v) for k, v in list((item.get("controls") or {}).items())[:3]},
                "source": str(item.get("source") or "用户填写")[:40], "status": "pending", "canonical": None,
            }
            if check["ok"]:
                entry["canonical"] = tagged(canonical_formula(formula, data.extra), spec.neutral)
                if role == "candidate":
                    legal.add(entry["canonical"])
            results.append(entry)
        run_id = f"R{now()[2:10].replace('-', '')}-{uuid.uuid4().hex[:5]}"
        hypothesis = {k: str(plan["hypothesis"].get(k, ""))[:500] for k in ("statement", "mechanism", "falsify")}
        record = {
            "run_id": run_id, "parent_run_id": plan.get("parent_run_id"), "created_at": now(), "status": "running",
            "question": text(plan, "question", 300), "mode": plan.get("mode", "rules"), "source": str(plan.get("source", ""))[:60],
            "source_hint": str(plan.get("source_hint") or "")[:120], "repairs": plan.get("repairs", []), "notes": plan.get("notes", []),
            "hypothesis": hypothesis, "choices": plan["choices"], "answers": answers, "dataset": data.summary(),
            "spec": spec.to_dict(), "engine": ENGINE_VERSION, "runtime": self.runtime,
            # Fixed before anything is measured, so the order of candidates cannot matter.
            "trials": max(len(self.store.tried(data.fingerprint, spec.horizon) | legal), 1),
            "results": results,
        }
        record["dates"] = [f"{d:%Y-%m-%d}" for d in data.dates]
        self.active[run_id] = {"record": record, "spec": spec, "label": label_matrix(data.panel, spec.horizon, spec.skip), "peers": self.peers(data, spec)}
        self.store.save_run(record)
        return record

    def peers(self, data: Dataset, spec: EvalSpec) -> list[tuple[str, str, np.ndarray]]:
        """Recompute formulas that passed before, for the redundancy check."""
        found = []
        for row in self.store.passed(data.fingerprint, spec.horizon):
            neutral = tuple(filter(None, row["canonical"].partition(TAG)[2].split("+")))
            try:
                found.append((row["canonical"], f"实验 #{row['id']}", factor_values(row["formula"], data.panel, EvalSpec(horizon=spec.horizon, skip=spec.skip, neutral=neutral, min_coverage=0.0))[0]))
            except (FormulaError, ComputeError):
                continue
        return found

    def step(self, params: dict) -> dict:
        """Process the next candidate, or close the run when none is left."""
        state = self.active.get(str(params.get("run_id")))
        if state is None:
            raise RequestError("这轮实验不在进行中。")
        record = state["record"]
        entry = next((r for r in record["results"] if r["status"] == "pending"), None)
        if entry is not None:
            self.process(entry, state)
            entry["reason"], entry["stages"] = entry.get("reason") or reason(entry), stages(entry)
            entry["experiment_id"] = self.store.save_experiment(record, clean(entry))
        if not any(r["status"] == "pending" for r in record["results"]):
            record["status"] = "done"
            noun = record["dataset"].get("noun", "股票")
            record["conclusion"], record["suggestions"] = rename(conclude(record), noun), rename(suggest(clean(record)), noun)
            self.store.save_run(clean(record))
            del self.active[record["run_id"]]
        return record

    def process(self, entry: dict, state: dict) -> None:
        record, spec = state["record"], state["spec"]
        data = self.load(record["dataset"]["id"])
        check = validate_formula(entry["formula"], data.extra)
        entry["validation"] = check
        if not check["ok"]:
            entry.update(status="illegal", error=check["error"])
            return
        identity = json.dumps([entry["canonical"], data.fingerprint, record["spec"], entry["direction"], entry["role"],
                               sorted(entry["controls"].items()), ENGINE_VERSION], sort_keys=True)
        entry["cache_key"] = hashlib.sha256(identity.encode()).hexdigest()[:20]
        known = self.store.find(entry["cache_key"])
        if known:
            keep = {k: entry[k] for k in ("name", "title", "logic", "source")}
            entry.update({**known["result"], **keep, "reused_from": known["id"], "reused_run": known["run_id"]})
            return
        # The same formula with other neutralisation is a variant, not a rival, so it is not compared with itself.
        others = [(name, values) for canonical, name, values in state["peers"] if canonical.partition(TAG)[0] != entry["canonical"].partition(TAG)[0]]
        try:
            outcome = evaluate(entry["formula"], data.panel, entry["direction"], spec, label=state["label"],
                               controls=entry["controls"], peers=others, trials=record["trials"], sealed=entry["role"] == "control")
        except (ComputeError, FormulaError) as exc:
            entry.update(status="compute_failed", error=str(exc), error_kind=exc.kind)
            return
        matrix = outcome.pop("matrix")
        entry.update(outcome, status=outcome["verdict"])
        # Controls explain other candidates. They come back as "control", with their out-of-sample still closed.
        if entry["status"] == "passed":
            state["peers"].append((entry["canonical"], entry["title"], matrix))

    # -- read back ----------------------------------------------------------
    def find_run(self, params: dict) -> dict:
        record = self.store.run(str(params.get("run_id")))
        if record is None:
            raise RequestError("没有找到这条实验记录。")
        return record

    def get(self, params: dict) -> dict:
        return self.find_run(params)

    def history(self, _params: dict) -> dict:
        rows = []
        for r in self.store.history():
            lead = next((x for x in r["results"] if x["role"] == "candidate" and x.get("in_sample")), None)
            rows.append({k: r.get(k) for k in ("run_id", "parent_run_id", "created_at", "question", "status", "source", "trials", "answers")} | {
                "dataset": r["dataset"]["name"], "horizon": r["spec"]["horizon"], "skip": r["spec"].get("skip", 0), "title": r.get("conclusion", {}).get("title", "未完成"),
                "level": r.get("conclusion", {}).get("level", "none"),
                "counts": {s: sum(x["status"] == s and x["role"] == "candidate" for x in r["results"]) for s in ("passed", "failed", "insufficient", "illegal", "compute_failed")},
                "lead": lead and {"title": lead["title"], "formula": lead["formula"], "status": lead["status"], "rank_ic": lead["in_sample"]["rank_ic"],
                                  "t": lead["in_sample"]["t"], "out": (lead.get("out_sample") or {}).get("rank_ic")},
            })
        return {"runs": rows}

    def report(self, params: dict) -> dict:
        record = self.find_run(params)
        if record["status"] != "done":
            raise RequestError("这轮实验没有完成，不能生成报告。")
        return {"run_id": record["run_id"], "markdown": render_report(record)}

    def window(self, params: dict) -> dict:
        """Answer "what happened here?" for a region marked on the RankIC chart."""
        record = self.find_run(params)
        result = next((r for r in record["results"] if r["name"] == params.get("name") and r.get("daily_rank_ic")), None)
        dates = record["dates"]
        if result is None or params.get("start") not in dates or params.get("end") not in dates:
            raise RequestError("选区无效，请重新拖选。")
        a, b = sorted((dates.index(params["start"]), dates.index(params["end"])))
        daily = np.array([np.nan if v is None else v for v in result["daily_rank_ic"]], dtype=float)
        padded = np.full(len(dates), np.nan)
        padded[: len(daily)] = daily
        inside, outside = padded[a : b + 1], np.concatenate([padded[:a], padded[b + 1 :]])
        inside, outside = inside[np.isfinite(inside)], outside[np.isfinite(outside)]
        if len(inside) < 5:
            raise RequestError("选区内不足 5 个有效交易日，或该区间的样本外检验尚未进行。")
        sign = result["direction"]
        aligned = float((sign * inside > 0).mean())
        facts = [f"{dates[a]} 至 {dates[b]}，{len(inside)} 个有效交易日。",
                 f"这段 RankIC 均值 {inside.mean():+.3f}，其余时间 {outside.mean():+.3f}。" if len(outside) else f"RankIC 均值 {inside.mean():+.3f}。",
                 f"{aligned:.0%} 的日子方向与假设一致。"]
        if len(outside) and sign * inside.mean() <= 0 < sign * outside.mean():
            facts.append("这段时间假设不成立，其余时间成立。可以检查这段时期的市场环境或数据是否有变化。")
        elif len(outside) and sign * inside.mean() > 2 * sign * outside.mean() > 0:
            facts.append("整体结果相当一部分来自这段时间，稳定性存疑。")
        return {"facts": facts, "note": "该说明仅描述已有结果，未重新检验，不能用于挑选表现较好的区间。"}

    def next(self, params: dict) -> dict:
        """Suggestions for the next round; with a model connected, it may add formulas."""
        record = self.find_run(params)
        ideas = list(record.get("suggestions", []))
        if self.llm is not None and params.get("ask_model"):
            from alpha_agent.agents.critique_agent import CritiqueAgent

            for item in CritiqueAgent(self.llm).run(record)[:3]:
                ideas.append({"id": f"model_{item['name']}", "title": f"模型建议：{item['title']}", "why": item["logic"],
                              "patch": {"formula": item["formula"], "title": item["title"]}, "validation": validate_formula(item["formula"], record["dataset"].get("extra", {}))})
        return {"suggestions": ideas}
