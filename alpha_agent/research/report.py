"""Markdown report built only from a stored run record."""

from __future__ import annotations

from alpha_agent.research.diagnose import STATUS


def num(value, digits: int = 4, signed: bool = True) -> str:
    return "—" if value is None else f"{value:{'+' if signed else ''}.{digits}f}"


def pct(value, digits: int = 1) -> str:
    return "—" if value is None else f"{value * 100:.{digits}f}%"


def table(header: list[str], rows: list[list]) -> list[str]:
    def cell(value) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header), *("| " + " | ".join(map(cell, r)) + " |" for r in rows)]


def code(text: str) -> str:
    return f"`{text.replace('`', '')}`"


def render_report(record: dict) -> str:
    """Every number below is read from ``record``; nothing is computed or rephrased here."""
    data, spec, plan = record["dataset"], record["spec"], record["hypothesis"]
    lines = [f"# {record['question']}", "", f"**结论：{record['conclusion']['title']}。** {record['conclusion']['text']}", "",
             f"实验编号 {code(record['run_id'])}，{record['created_at']}，候选来源：{record['source']}，引擎 {record['engine']}。"]
    if record.get("parent_run_id"):
        lines.append(f"上一轮实验：{code(record['parent_run_id'])}。")
    lines += ["", "## 1. 假设", "", plan["statement"], "", f"- 可能的机制：{plan['mechanism']}", f"- 什么结果算不支持：{plan['falsify']}"]
    for item in record.get("choices", []):
        label = next((o["label"] for o in item["options"] if str(o["value"]) == str(item["selected"])), item["selected"])
        lines.append(f"- 已确认：{item['question']} {label}")
    lines += [f"- 注意：{note}" for note in record.get("notes", [])]
    if record.get("source_hint"):
        lines.append(f"- 灵感来源提示（不构成证据）：{record['source_hint']}")

    lines += ["", "## 2. 数据", "", f"{data['name']}。{data['about']}", "", f"> {data['caution']}", "",
              f"{data['assets']} 个标的，{data['days']} 日，{data['start']} 至 {data['end']}，数据指纹 {code(data['fingerprint'])}。"]
    if data.get("source"):
        lines.append(f"来源：{data['source']}")
    marks = {"pass": "通过", "warn": "提醒", "fail": "不通过"}
    lines += ["", *table(["数据检查", "结果", "说明"], [[c["label"], marks[c["status"]], c["detail"]] for c in data["checks"]])]

    lines += ["", "## 3. 候选与结果", "",
              *table(["候选", "公式", "状态", "样本内 RankIC", "t 值", "样本外 RankIC", "原因"], [[
                  r["title"], code(r["formula"]), STATUS[r["status"]] + ("（复用）" if r.get("reused_from") else ""),
                  num((r.get("in_sample") or {}).get("rank_ic")), num((r.get("in_sample") or {}).get("t"), 2),
                  num((r.get("out_sample") or {}).get("rank_ic")) if r.get("out_sample") else "未打开", r["reason"],
              ] for r in record["results"]])]

    for r in record["results"]:
        if not r.get("in_sample"):
            continue
        lines += ["", f"### {r['title']}", "", r["logic"], ""]
        if r.get("checks"):
            lines += table(["检查", "结果", "实际", "要求"], [[c["label"], "通过" if c["passed"] else "不通过", c["value"], c["need"]] for c in r["checks"]])
            lines.append("")
        segments = [("样本内", r["in_sample"])] + ([("样本外", r["out_sample"])] if r.get("out_sample") else [])
        lines += table(["区间", "天数", "IC", "RankIC", "ICIR", "方向正确的天数", *[f"第 {i + 1} 组{'（因子最低）' if i == 0 else '（因子最高）' if i == spec['groups'] - 1 else ''}" for i in range(spec["groups"])]], [[
            name, s["days"], num(s["ic"]), num(s["rank_ic"]), num(s["icir"], 2), pct(s["hit_rate"]), *[pct(v, 2) for v in s["group_excess"]]] for name, s in segments])
        lines += ["", f"覆盖率 {pct(r['coverage'])}，最高分组每日更换 {pct(r['turnover'])}，与已通过因子的最高相关 {num(r['max_correlation'], 2, False)}，复杂度 {r['complexity']:g}。"]

    if record.get("suggestions"):
        lines += ["", "## 4. 下一步", "", *[f"- **{s['title']}**：{s['why']}" for s in record["suggestions"]]]
    lines += ["", "## 5. 怎么算的", "",
              f"- 每天收盘后计算因子，与“次日开盘买入、{spec['horizon']} 日后开盘卖出”的收益比较。",
              f"- 前 {spec['in_sample']:.0%} 的日期为样本内，之后为样本外，中间留出 {spec['horizon'] + 1} 日，避免收益区间重叠。只有通过样本内的候选才打开样本外。",
              f"- 预测期重叠，t 值使用 Newey-West 调整（滞后 {spec['horizon']} 日）。",
              f"- 同一数据、同一预测期下已尝试 {record['trials']} 个不同公式，显著性门槛为 {spec['alpha']} ÷ {record['trials']}。",
              "- 每个候选都做过防泄漏测试：改动某日之后的全部数据，之前的因子值必须不变。",
              "", "## 6. 局限", "",
              "- 分组数字是预测期内相对全体平均的涨跌，不是策略收益。没有计入交易成本、滑点、停牌、涨跌停和融券限制。",
              "- 样本外只有一段，不是滚动检验。重复查看同一段样本外会逐渐失去意义。",
              "- 显著性校正只统计本机记录过的尝试，不包括其他地方试过的公式。",
              "- 仅用于研究流程与历史对照，不构成投资建议。", ""]
    return "\n".join(lines)
