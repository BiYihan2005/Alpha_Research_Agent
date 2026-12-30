"""Data checks that run before any formula. A failed check stops the run."""

from __future__ import annotations

import pandas as pd

REQUIRED_COLUMNS = ["date", "asset", "open", "high", "low", "close", "volume"]
PRICES = ["open", "high", "low", "close"]


class DataQualityError(ValueError):
    """Raised when raw data cannot support a trustworthy calculation."""

    def __init__(self, checks: list[dict]) -> None:
        self.checks = checks
        super().__init__("；".join(c["detail"] for c in checks if c["status"] == "fail"))


def check_raw_prices(df: pd.DataFrame) -> list[dict]:
    """Check a long-format table. Status is ``pass``, ``warn`` or ``fail``."""
    checks: list[dict] = []

    def add(key: str, label: str, status: str, detail: str) -> None:
        checks.append({"id": key, "label": label, "status": status, "detail": detail})

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        add("schema", "必需字段", "fail", f"缺少字段：{'、'.join(missing)}。")
        return checks
    add("schema", "必需字段", "pass", "日期、标的、开高低收和成交量齐全。")

    duplicated = int(df.duplicated(["date", "asset"]).sum())
    add("unique", "唯一性", "fail" if duplicated else "pass",
        f"有 {duplicated} 行日期和标的重复，无法确定用哪一条。" if duplicated else "每个标的每天只有一条记录。")

    bad_price = int((df[PRICES] <= 0).any(axis=1).sum() + (df["volume"] < 0).sum())
    add("positive", "价格与成交量为正", "fail" if bad_price else "pass",
        f"有 {bad_price} 行价格不为正或成交量为负。" if bad_price else "没有非正价格或负成交量。")

    slack = 1e-6 * df["close"].abs()
    crossed = int(((df["high"] + slack < df[["open", "close"]].max(axis=1)) | (df["low"] - slack > df[["open", "close"]].min(axis=1))).sum())
    add("ohlc", "高低价关系", "fail" if crossed else "pass",
        f"有 {crossed} 行开盘价或收盘价超出当日高低价。" if crossed else "开收盘价都在当日高低价之内。")

    days, assets = df["date"].nunique(), df["asset"].nunique()
    absent = 1 - len(df.drop_duplicates(["date", "asset"])) / max(days * assets, 1)
    empty = float(df[PRICES + ["volume"]].isna().any(axis=1).mean())
    gap = max(absent, 0) + empty
    status = "fail" if gap > 0.3 else "warn" if gap > 0 else "pass"
    add("gaps", "缺失", status,
        f"约 {gap:.1%} 的“日期×标的”没有完整行情。已按交易日历对齐并留空，不做填补。" if gap else "没有缺失的“日期×标的”。")

    ordered = df.sort_values(["asset", "date"])
    jump = ordered.groupby("asset")["close"].transform(lambda s: s / s.shift(1) - 1).abs()
    jumps = int((jump > 0.5).sum())
    add("jumps", "异常跳价", "warn" if jumps else "pass",
        f"有 {jumps} 处单日涨跌超过 50%，请核对是真实行情，还是拆股后没有复权。" if jumps else "没有超过 50% 的单日跳价。")

    add("size", "样本规模", "pass" if assets >= 20 and days >= 120 else "warn",
        f"{assets} 个标的、{days} 个交易日。" + ("" if assets >= 20 and days >= 120 else "少于 20 个标的或 120 日，排序类指标噪声很大，最高只能得到“证据不足”。"))
    return checks
