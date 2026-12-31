"""Named datasets with provenance, checks and a fingerprint."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_agent.data.loader import build_panel, read_prices
from alpha_agent.data.scenarios import simulate
from alpha_agent.data.quality import DataQualityError, check_raw_prices
from alpha_agent.datasets.columns import OPTIONAL, REQUIRED, TableError, align

DATA_DIR = Path(__file__).resolve().parents[2] / "data_sample"
KNOWN = {*REQUIRED, *OPTIONAL}
TRAITS = ("market_cap", "industry")

BUILT_IN = {
    "stall": {
        "name": "合成市场 A：规律存在", "kind": "synthetic",
        "about": "60 个虚构标的、480 日。人为植入：放量但 5 日涨幅不足 0.5% 之后，5 天内每天多跌约 0.35%。",
        "caution": "规律是人为植入的。通过检验仅说明系统能够识别该规律，不代表真实市场存在同样的规律。",
    },
    "null": {
        "name": "合成市场 B：没有规律", "kind": "synthetic",
        "about": "60 个虚构标的、480 日。价格与成交量、与自身过去都无关。",
        "caution": "数据不含任何规律，任何“通过”结论均为误报。",
    },
    "break": {
        "name": "合成市场 C：规律中途消失", "kind": "synthetic",
        "about": "60 个虚构标的、480 日。前 55% 的时间与市场 A 规则相同，之后规律停止。",
        "caution": "用于检验系统能否识别已经失效的规律。",
    },
    "cn30": {
        "name": "真实行情：30 只 A 股", "kind": "public",
        "about": "上交所 30 只 A 股，2024-01-02 至 2025-12-31，共 485 个交易日。内置日线，无需连接行情接口。",
        "caution": "事后选取交易记录完整的股票，有幸存者偏差。数据源未说明复权口径，不能代表全市场或实际交易收益。",
        "source": "zcxi/suju（Hugging Face，CC BY 4.0），截取样本、统一列名并计算成交均价。详见 data_sample/cn30.md。",
        "file": "cn30_daily.csv",
    },
    "us8": {
        "name": "真实行情：8 只美股", "kind": "public",
        "about": "AAPL、ADM、AMZN、BG、F、HUM、INTC、LLY，2023-01-03 至 2024-06-28，共 374 日。",
        "caution": "仅 8 只股票，且为事后选取，存在幸存者偏差；未计入分红。按现行规则，结论只能为“证据不足”。",
        "source": "securities-js/market-data（CC BY 4.0），截取区间并统一列名。",
        "file": "us8_daily.csv",
    },
    "sample": {
        "name": "旧版合成样本（v0.1）", "kind": "synthetic",
        "about": "20 个虚构标的、120 日。生成时植入了较强的 5 日价格反转，成交量为随机噪声。",
        "caution": "仅用于复现 v0.1 的结果。其 RankIC 0.2–0.4 来自植入的反转，与成交量无关。",
        "file": "ohlcv_sample.csv",
    },
}


# Slice the raw rows first. Even rolling fields and forward labels must stay inside each year.
for _year in (2024, 2025):
    BUILT_IN[f"cn30-{_year}"] = {
        **BUILT_IN["cn30"], "name": f"沪市 30 只 · {_year} 年",
        "about": f"同一组沪市股票，仅使用 {_year} 年的日线。每年单独预热并留出后段检验。",
    }


@dataclass
class Dataset:
    """A panel plus everything needed to say what it can and cannot support."""

    id: str
    info: dict
    panel: pd.DataFrame
    checks: list[dict]
    fingerprint: str

    @property
    def dates(self) -> pd.DatetimeIndex:
        return self.panel.index.levels[0]

    @property
    def assets(self) -> list[str]:
        return list(self.panel.index.levels[1])

    @property
    def extra(self) -> dict[str, str]:
        """Fields beyond prices, with their labels. Only these widen what a formula may name."""
        return self.info.get("extra", {})

    def summary(self) -> dict:
        return {
            "id": self.id, **{k: v for k, v in self.info.items() if k != "file"},
            "fingerprint": self.fingerprint, "assets": len(self.assets), "days": len(self.dates),
            "start": f"{self.dates[0]:%Y-%m-%d}", "end": f"{self.dates[-1]:%Y-%m-%d}",
            "fields": [c for c in self.panel.columns if self.panel[c].notna().any()], "extra": self.extra,
            "checks": self.checks,
        }


def fingerprint(raw: pd.DataFrame, extra: Iterable[str] = ()) -> str:
    """Hash the prices and custom fields, so results from different data are never mixed up."""
    cols = ["open", "high", "low", "close", "volume", *sorted(extra)]
    ordered = raw.sort_values(["date", "asset"])
    digest = hashlib.sha256()
    digest.update("|".join(ordered["asset"]).encode())
    digest.update(",".join(f"{d:%Y%m%d}" for d in ordered["date"].unique()).encode())
    digest.update(",".join(cols[5:]).encode())  # Empty for plain prices, whose fingerprint stays as it was.
    if "industry" in cols:
        cols.remove("industry")
        digest.update("|".join(ordered["industry"].fillna("").astype(str)).encode())
    digest.update(np.round(ordered[cols].to_numpy(float), 6).tobytes())
    return digest.hexdigest()[:12]


def make_dataset(dataset_id: str, raw: pd.DataFrame, info: dict) -> Dataset:
    """Check raw rows and build the panel. A failed check raises."""
    raw = read_prices(raw)
    checks = check_raw_prices(raw)
    if any(c["status"] == "fail" for c in checks):
        raise DataQualityError(checks)
    extra = info.get("extra", {})
    raw = raw[[c for c in raw.columns if c in KNOWN or c in extra]]
    # Market value and industry decide a neutralised result, so they belong to the identity of outside data.
    traits = () if info["kind"] == "synthetic" else [c for c in TRAITS if c in raw]
    return Dataset(dataset_id, info, build_panel(raw), checks, fingerprint(raw, [*extra, *traits]))


def attach(base: Dataset, rows: pd.DataFrame, extra: dict[str, str], info: dict, *, counts: bool, checks: list[dict]) -> Dataset:
    """Join the user's own fields to prices that are already loaded. The base is left as it was."""
    traits = [c for c in TRAITS if c in rows]
    values, found = align(rows.drop(columns=traits) if extra else rows, base.dates, base.assets, counts=counts and bool(extra))
    if extra and traits:  # A share's value and industry are states: the latest known one holds.
        values = values.join(align(rows[["date", "asset", *traits]], base.dates, base.assets, counts=False)[0])
    if not found["matched"]:
        raise TableError(f"文件中的代码与所选行情没有一只对得上。行情代码写法例如 {base.assets[0]}，文件中例如 {rows['asset'].iloc[0]}。")
    if not found["days"]:
        raise TableError(f"文件日期与所选行情没有重叠。行情区间为 {base.dates[0]:%Y-%m-%d} 至 {base.dates[-1]:%Y-%m-%d}。")
    share = found["matched"] / len(base.assets)
    detail = f"匹配 {found['matched']} / {len(base.assets)} 只标的、{found['days']} / {len(base.dates)} 个交易日。"
    if found["moved"]:
        detail += f"{found['moved']} 条非交易日记录已归入下一交易日{'并累加' if counts else ''}。"
    if found["filled"]:
        detail += f"文件区间内有 {found['filled']} 处无记录，按 0 计。"
    panel = base.panel.drop(columns=[c for c in values if c in base.panel]).join(values)
    note = {"id": "attach", "label": "附加字段匹配", "status": "pass" if share >= 0.8 and found["days"] >= 0.8 * len(base.dates) else "warn", "detail": detail}
    digest = hashlib.sha256(base.fingerprint.encode())
    digest.update(",".join(values.columns).encode())
    if "industry" in values:
        digest.update("|".join(values["industry"].fillna("").astype(str)).encode())
    digest.update(np.round(values.drop(columns="industry", errors="ignore").to_numpy(float), 6).tobytes())
    return Dataset(info["id"], {**{k: v for k, v in info.items() if k != "id"}, "extra": {**base.extra, **extra}}, panel,
                   [c for c in base.checks if c["id"] not in ("attach", "read")] + checks + [note], digest.hexdigest()[:12])


def load_builtin(dataset_id: str) -> Dataset:
    if dataset_id not in BUILT_IN:
        raise KeyError(dataset_id)
    info = BUILT_IN[dataset_id]
    raw = pd.read_csv(DATA_DIR / info["file"]) if "file" in info else simulate(dataset_id)
    if dataset_id.startswith("cn30-"):
        raw = raw.loc[raw["date"].str.startswith(dataset_id.split("-")[1] + "-")].copy()
    return make_dataset(dataset_id, raw, info)
