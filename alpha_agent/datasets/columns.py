"""Read a CSV as people actually have it: other column names, codes and date styles.

Nothing here decides silently. ``guess`` proposes a meaning for each column, the page
shows the proposal, and only the confirmed mapping is applied.
"""

from __future__ import annotations

import io
import keyword
import re
import unicodedata

import numpy as np
import pandas as pd

from alpha_agent.dsl.operator_registry import get_operator
from alpha_agent.dsl.validator import ALLOWED_VARIABLES

REQUIRED = ("date", "asset", "open", "high", "low", "close", "volume")
OPTIONAL = ("amount", "vwap", "market_cap", "industry")
FORUM = {"posts": "发帖数", "positive": "正面帖子数", "negative": "负面帖子数"}
LABELS = {
    "date": "日期", "asset": "股票代码", "open": "开盘价", "high": "最高价", "low": "最低价", "close": "收盘价", "volume": "成交量",
    "amount": "成交额", "vwap": "成交均价", "market_cap": "市值", "industry": "行业", **FORUM,
}
MAX_CUSTOM = 20

# Compared after removing case, spaces and punctuation. Covers this project, Tushare and common database exports.
ALIASES = {
    "date": "date tradedate trddt tradingdate datetime day 日期 交易日期 交易日 统计日期 时间",
    "asset": "asset code symbol stkcd scode tscode ticker stockcode secucode 代码 股票代码 证券代码 标的",
    "open": "open opnprc openprice 开盘价 开盘", "high": "high hiprc highprice 最高价 最高", "low": "low loprc lowprice 最低价 最低",
    "close": "close clsprc closeprice 收盘价 收盘", "volume": "volume vol dnshrtrd 成交量 成交股数",
    "amount": "amount dnvaltrd turnovervalue 成交额 成交金额", "vwap": "vwap 均价 成交均价",
    "market_cap": "marketcap totalmv dsmvtll 总市值 市值", "industry": "industry indcd 行业 行业名称 行业代码",
    "posts": "posts post totalposts tpostnum postnum postcount 发帖数 发帖量 帖子数 帖子总数 总发帖量 当日帖子总数",
    "positive": "positive pos pospost pospostnum positiveposts 正面帖子数 正面帖子量 正面帖数 积极帖子数 看涨帖数",
    "negative": "negative neg negpost negpostnum negativeposts 负面帖子数 负面帖子量 负面帖数 消极帖子数 看跌帖数",
}
LOOKUP = {name: field for field, names in ALIASES.items() for name in names.split()}


class TableError(ValueError):
    """The file cannot be read as described. The message is safe to show."""


def read_table(body: str) -> pd.DataFrame:
    """Every cell stays text, so 000001 keeps its zeros and 20240102 is not read as a number."""
    first = body.lstrip("\ufeff\r\n ").partition("\n")[0]
    separator = max(",\t;", key=first.count)
    if separator not in first:
        raise TableError("文件首行须为列名，且各列以逗号、分号或制表符分隔。Excel 文件请先另存为 CSV。")
    try:
        table = pd.read_csv(io.StringIO(body.lstrip("\ufeff")), sep=separator, dtype=str, skipinitialspace=True)
    except (ValueError, TypeError) as exc:
        raise TableError(f"无法读取该 CSV 文件：{str(exc)[:120]}") from exc
    table.columns = [str(c).strip() for c in table.columns]
    if not len(table):
        raise TableError("文件只有列名，没有数据。")
    return table


def field_name(header: str) -> str:
    """The name a custom column gets inside formulas."""
    name = re.sub(r"\W+", "_", unicodedata.normalize("NFKC", header)).strip("_").lower()[:30]
    if not name or name[0].isdigit():
        name = f"x_{name}".rstrip("_")
    if name in ALLOWED_VARIABLES or name in LABELS or keyword.iskeyword(name) or get_operator(name):
        name += "_x"
    return name


def guess(header: str) -> str:
    """A known field, or ``""`` when the header says nothing we recognise."""
    return LOOKUP.get(re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", header)).lower(), "")


def numbers(values: pd.Series) -> pd.Series:
    return pd.to_numeric(values.str.replace(",", "", regex=False).str.strip(), errors="coerce").astype(float)


def inspect(body: str) -> dict:
    """Propose what each column means. Unknown numeric columns are offered as custom fields."""
    table, used, columns = read_table(body), set(), []
    for header in table.columns:
        target, sample = guess(header), table[header].dropna()
        if target and target in used:
            target = ""
        elif not target and len(sample) and numbers(sample.tail(50)).notna().mean() > 0.8:
            target = "custom"
        used.add(target)
        columns.append({"name": header, "target": target, "field": field_name(header), "sample": sample.tail(3).tolist()})
    missing = [f for f in REQUIRED if f not in used]
    extras = [c for c in columns if c["target"] in FORUM or c["target"] in OPTIONAL or c["target"] == "custom"]
    kind = "prices" if not missing else "extra" if not {"date", "asset"} & set(missing) and extras else "unknown"
    return {"kind": kind, "columns": columns, "missing": [LABELS[f] for f in missing], "counts": any(f in used for f in FORUM),
            "targets": [{"id": f, "label": f"{label}（{f}）"} for f, label in LABELS.items()]}


def dates(values: pd.Series) -> pd.Series:
    """2024-01-02, 2024/1/2 and 20240102 are all accepted."""
    known = {}
    for text in values.dropna().unique():
        cleaned = text.strip().removesuffix(".0")
        known[text] = pd.to_datetime(cleaned, format="%Y%m%d" if re.fullmatch(r"\d{8}", cleaned) else None, errors="coerce")
    return pd.to_datetime(values.map(known)).dt.normalize()


def codes(values: pd.Series) -> pd.Series:
    """Spreadsheets drop leading zeros. They are put back when every code is a short number."""
    cleaned = values.str.strip().str.upper()
    known = cleaned.dropna()
    if len(known) and known.str.fullmatch(r"\d{1,6}").all():
        cleaned = cleaned.str.zfill(6)
    return cleaned


def code_key(code: str) -> str:
    """600519, sh600519 and 600519.SH name the same share."""
    match = re.fullmatch(r"(?:SH|SZ|BJ)?\.?(\d{6})(?:\.(?:SH|SZ|BJ|SS|XSHG|XSHE))?", code.upper())
    return match.group(1) if match else code.upper()


def apply(body: str, mapping: dict[str, str] | None) -> tuple[pd.DataFrame, dict[str, str], list[dict]]:
    """Rows with standard names, labels of the extra fields, and what had to be cleaned."""
    table = read_table(body)
    if mapping is None:
        mapping = {c["name"]: c["target"] for c in inspect(body)["columns"]}
    names, extra = {}, {}
    for header, target in mapping.items():
        if not target:
            continue
        if header not in table.columns or target != "custom" and target not in LABELS:
            raise TableError(f"列“{str(header)[:30]}”的设置无效，请重新选择文件。")
        name = field_name(header) if target == "custom" else target
        if name in names.values():
            raise TableError(f"有两列都对应“{LABELS.get(name, name)}”，请只保留一列。")
        names[header] = name
        if target == "custom" or target in FORUM:
            extra[name] = FORUM.get(name, header[:30])
    if len(extra) > MAX_CUSTOM:
        raise TableError(f"自定义字段不能超过 {MAX_CUSTOM} 个，请将不需要的列设为“不导入”。")
    absent = [LABELS[f] for f in ("date", "asset") if f not in names.values()]
    if absent:
        raise TableError(f"没有指定{'、'.join(absent)}所在的列。")

    out = table[list(names)].rename(columns=names)
    raw_dates, out["date"] = out["date"], dates(out["date"])
    # Database exports often put a second title row or units under the header.
    titles = int(out["date"].head(3).isna().sum())
    if out["date"].isna().head(titles).all():
        out, raw_dates = out.iloc[titles:], raw_dates.iloc[titles:]
    out = out.assign(asset=codes(out["asset"]))
    if out["date"].isna().any() or out["asset"].isna().any():
        bad = out.index[out["date"].isna() | out["asset"].isna()][0]
        raise TableError(f"第 {bad + 2} 行的日期或代码无法识别（日期为 {str(raw_dates.loc[bad])[:20]}）。")
    if not len(out):
        raise TableError("没有可识别的数据行，请检查日期列。")
    notes = [f"已跳过列名下方的 {titles} 行说明文字"] if titles else []
    for name in out.columns.difference(["date", "asset", "industry"]):
        parsed = numbers(out[name])
        broken = int((parsed.isna() & out[name].notna()).sum())
        if broken:
            notes.append(f"{LABELS.get(name) or extra[name]}有 {broken} 个非数字值，按缺失处理")
        out[name] = parsed
    checks = [{"id": "read", "label": "文件解析", "status": "warn" if notes else "pass",
               "detail": "；".join(notes) + "。" if notes else f"共 {len(out)} 行，日期、代码与数值均已识别。"}]
    return out.reset_index(drop=True), extra, checks


def align(rows: pd.DataFrame, calendar: pd.DatetimeIndex, assets: list[str], *, counts: bool) -> tuple[pd.DataFrame, dict]:
    """Put dated observations on the trading calendar without using anything early.

    A weekend observation is first usable on the next trading day. ``counts`` adds such days
    together; days without a record inside the file's own range are zero. Otherwise the
    latest known value is carried forward.
    """
    known: dict[str, list[str]] = {}
    for name in assets:
        known.setdefault(code_key(name), []).append(name)
    keys = rows["asset"].map(code_key)
    # One forum code may only stand for one listed code, otherwise the match is a guess.
    to_asset = {k: v[0] for k, v in known.items() if len(v) == 1}
    rows = rows.assign(asset=keys.map(to_asset)).dropna(subset=["asset"])
    matched = sorted(rows["asset"].unique())
    first, last = rows["date"].min(), rows["date"].max()
    position = np.asarray(calendar.searchsorted(rows["date"]))
    if counts:  # Older posts must not pile up on the first trading day.
        keep = (position < len(calendar)) & (rows["date"] > calendar[0] - pd.Timedelta(days=1)).to_numpy()
    else:
        keep = position < len(calendar)
    rows, position = rows.loc[keep], position[keep]
    fields = [c for c in rows.columns if c not in ("date", "asset")]
    grid = pd.MultiIndex.from_product([calendar, assets], names=["date", "asset"])
    if not len(rows):
        return pd.DataFrame(np.nan, index=grid, columns=fields), {"matched": len(matched), "days": 0}
    moved = int((calendar[position] != rows["date"]).sum())
    rows = rows.sort_values("date", kind="stable") if not counts else rows
    keyed = rows.assign(date=calendar[np.sort(position)] if not counts else calendar[position]).groupby(["date", "asset"])[fields]
    out = (keyed.sum(min_count=1) if counts else keyed.last()).reindex(grid)
    if counts:
        day = grid.get_level_values("date")
        covered = grid.get_level_values("asset").isin(matched) & (day >= first) & (day <= last)
        blank = out.isna().all(axis=1).to_numpy() & covered
        out.loc[blank] = 0.0
        filled = int(blank.sum())
    else:
        out, filled = out.groupby(level="asset").ffill(), 0
    return out, {"matched": len(matched), "days": int(out.notna().any(axis=1).groupby(level="date").any().sum()), "moved": moved, "filled": filled}
