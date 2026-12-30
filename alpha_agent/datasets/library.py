"""Named datasets with provenance, checks and a fingerprint."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_agent.data.loader import build_panel, read_prices
from alpha_agent.data.scenarios import simulate
from alpha_agent.data.quality import DataQualityError, check_raw_prices

DATA_DIR = Path(__file__).resolve().parents[2] / "data_sample"

BUILT_IN = {
    "stall": {
        "name": "合成市场 A：规律存在", "kind": "synthetic",
        "about": "60 个虚构标的、480 日。人为植入：放量但 5 日涨幅不足 0.5% 之后，5 天内每天多跌约 0.35%。",
        "caution": "规律是人为植入的。通过只说明系统能把它找出来，不说明真实市场有这个规律。",
    },
    "null": {
        "name": "合成市场 B：没有规律", "kind": "synthetic",
        "about": "60 个虚构标的、480 日。价格与成交量、与自身过去都无关。",
        "caution": "这里没有规律可找，任何“通过”都是误报。",
    },
    "break": {
        "name": "合成市场 C：规律中途消失", "kind": "synthetic",
        "about": "60 个虚构标的、480 日。前 55% 的时间与市场 A 规则相同，之后规律停止。",
        "caution": "用来检查系统会不会被过去有效、后来失效的规律骗过。",
    },
    "us8": {
        "name": "真实行情：8 只美股", "kind": "public",
        "about": "AAPL、ADM、AMZN、BG、F、HUM、INTC、LLY，2023-01-03 至 2024-06-28，共 374 日。",
        "caution": "只有 8 只股票，且是事后挑选，有幸存者偏差；未计分红。按规则最高只能得到“证据不足”。",
        "source": "securities-js/market-data（CC BY 4.0），截取区间并统一列名。",
        "file": "us8_daily.csv",
    },
    "sample": {
        "name": "旧版合成样本（v0.1）", "kind": "synthetic",
        "about": "20 个虚构标的、120 日。生成时写死了很强的 5 日价格反转，成交量是纯噪声。",
        "caution": "仅为复现 v0.1 保留。它的 RankIC 0.2–0.4 来自植入的反转，与成交量无关。",
        "file": "ohlcv_sample.csv",
    },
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

    def summary(self) -> dict:
        return {
            "id": self.id, **{k: v for k, v in self.info.items() if k != "file"},
            "fingerprint": self.fingerprint, "assets": len(self.assets), "days": len(self.dates),
            "start": f"{self.dates[0]:%Y-%m-%d}", "end": f"{self.dates[-1]:%Y-%m-%d}",
            "fields": [c for c in self.panel.columns if self.panel[c].notna().any()],
            "checks": self.checks,
        }


def fingerprint(raw: pd.DataFrame) -> str:
    """Hash the prices, so results from different data are never mixed up."""
    cols = ["open", "high", "low", "close", "volume"]
    ordered = raw.sort_values(["date", "asset"])
    digest = hashlib.sha256()
    digest.update("|".join(ordered["asset"]).encode())
    digest.update(",".join(f"{d:%Y%m%d}" for d in ordered["date"].unique()).encode())
    digest.update(np.round(ordered[cols].to_numpy(float), 6).tobytes())
    return digest.hexdigest()[:12]


def make_dataset(dataset_id: str, raw: pd.DataFrame, info: dict) -> Dataset:
    """Check raw rows and build the panel. A failed check raises."""
    raw = read_prices(raw)
    checks = check_raw_prices(raw)
    if any(c["status"] == "fail" for c in checks):
        raise DataQualityError(checks)
    return Dataset(dataset_id, info, build_panel(raw), checks, fingerprint(raw))


def load_builtin(dataset_id: str) -> Dataset:
    if dataset_id not in BUILT_IN:
        raise KeyError(dataset_id)
    info = BUILT_IN[dataset_id]
    raw = pd.read_csv(DATA_DIR / info["file"]) if "file" in info else simulate(dataset_id)
    return make_dataset(dataset_id, raw, info)
