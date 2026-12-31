"""Markdown report built only from a stored run record."""

from __future__ import annotations

from alpha_agent.evaluation.regression import NEUTRAL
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


def portfolio_lines(found: list, r: dict, spec: dict) -> list[str]:
    rows = []
    for name, p in found:
        for who, s in (("所选组", p["portfolio"]), ("等权基准", p["market"])):
            rows.append([name, who, pct(s["total"]), pct(s["annual"]), pct(s["volatility"]), num(s["sharpe"], 2), pct(s["drawdown"])])
    first = found[0][1]
    return [f"**组合回测（仅供参考，不参与判定）。** 每 {first['holding']} 日调整一次，等权持有因子值{'最高' if r['direction'] > 0 else '最低'}的 1/{spec['groups']} 标的，"
            f"信号次日开盘成交，买入、卖出成本各按 {pct(spec['cost'], 2)}计算。基准为同期全部可排序标的的等权组合，不计成本。", "",
            *table(["区间", "组合", "累计收益", "年化收益", "年化波动", "夏普比率", "最大回撤"], rows), "",
            "；".join(f"{name}（{p['start']} 至 {p['end']}）年化超额收益 {pct(p['excess_annual'])}，平均持有 {p['size']:.0f} 个标的，每期换手率 {pct(p['turnover'])}" for name, p in found) + "。",
            "", "未模拟滑点、停牌、涨跌停、最小交易单位和融券限制。夏普比率按无风险利率为零计算。"]


def regression_lines(found: list, _r: dict, spec: dict) -> list[str]:
    rows = [[name, f"({i + 1})", x["name"], pct(x["coefficient"], 3), num(x["t"], 2), "< 0.0001" if x["p"] < 0.0001 else f"{x['p']:.4f}", "是" if model["industry"] else "否", model["days"], pct(model["r2"])]
            for name, models in found for i, model in enumerate(models) for x in model["rows"]]
    return ["**Fama-MacBeth 回归（仅供参考，不参与判定）。** 每日以预测期收益对标准化后的变量作横截面回归，再检验系数的时间序列均值。系数为变量每提高一个标准差所对应的预测期收益。"
            f"t 值使用 Newey-West 调整（滞后 {spec['horizon']} 日），p 值为双侧。", "",
            *table(["区间", "模型", "变量", "系数", "t 值", "p 值", "控制行业", "天数", "平均 R²"], rows)]


def render_report(record: dict) -> str:
    """Every number below is read from ``record``; nothing is computed or rephrased here."""
    data, spec, plan = record["dataset"], record["spec"], record["hypothesis"]
    skip = spec.get("skip", 0)
    holding = spec["horizon"] - skip
    lines = [f"# {record['question']}", "", f"**结论：{record['conclusion']['title']}。** {record['conclusion']['text']}", "",
             f"实验编号 {code(record['run_id'])}，{record['created_at']}，候选来源：{record['source']}，引擎 {record['engine']}。"]
    if record.get("parent_run_id"):
        lines.append(f"上一轮实验：{code(record['parent_run_id'])}。")
    lines += ["", "## 1. 假设", "", plan["statement"], "", f"- 可能的机制：{plan['mechanism']}", f"- 判定为不支持的情形：{plan['falsify']}"]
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
                  num((r.get("out_sample") or {}).get("rank_ic")) if r.get("out_sample") else "未进行", r["reason"],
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
        if r.get("after_cost"):
            rows = [[name, pct(c["gross"], 2), pct(c["turnover"]), pct(c["net"], 2), pct(c["break_even"], 2)]
                    for name, c in (("样本内", r["after_cost"]["in_sample"]), ("样本外", r["after_cost"]["out_sample"])) if c]
            lines += ["", f"交易成本估算（买入、卖出成本各按 {pct(spec['cost'], 2)}计算，仅供参考，不参与判定）：", "",
                      *table(["区间", f"所选组每 {holding} 日超额收益", "每期换手率", "扣除成本后", "盈亏平衡成本（单边）"], rows)]
            lines += ["", "样本内换用其他预测期的 RankIC：" + "，".join(f"{d['horizon']} 日 {num(d['rank_ic'], 3)}" for d in r["decay"]) + "。更换预测期须另行登记检验。"]
        for part in ("portfolio", "regression"):
            found = [(name, r[part][key]) for name, key in (("样本内", "in_sample"), ("样本外", "out_sample")) if (r.get(part) or {}).get(key)]
            if found:
                lines += ["", *(portfolio_lines if part == "portfolio" else regression_lines)(found, r, spec)]

    if record.get("suggestions"):
        lines += ["", "## 4. 下一步", "", *[f"- **{s['title']}**：{s['why']}" for s in record["suggestions"]]]
    lines += ["", "## 5. 计算方法", "",
              f"- 每个交易日收盘后计算因子，与{f'第 {skip + 1}–' + str(spec['horizon']) + ' 个交易日（以开盘价计）' if skip else '“次日开盘买入、' + str(spec['horizon']) + ' 日后开盘卖出”'}的收益比较。",
              f"- 前 {spec['in_sample']:.0%} 的日期为样本内，之后为样本外，中间留出 {spec['horizon'] + 1} 日，避免收益区间重叠。仅对通过样本内检查的候选进行样本外检验。",
              f"- 预测期重叠，t 值使用 Newey-West 调整（滞后 {spec['horizon']} 日）。",
              f"- 同一数据、同一预测期下已尝试 {record['trials']} 个不同公式，显著性门槛为 {spec['alpha']} ÷ {record['trials']}。",
              *([f"- 因子已作{'和'.join(NEUTRAL[k][0] for k in spec['neutral'])}中性化：每日用因子排名对{'、'.join({'industry': '行业虚拟变量', 'size': '对数市值'}[k] for k in spec['neutral'])}回归，以残差进行全部检验。"] if spec.get("neutral") else []),
              "- 每个候选都做过防泄漏测试：改动某日之后的全部数据，之前的因子值必须不变。",
              "", "## 6. 局限", "",
              "- 分组数值为预测期内相对全体平均的收益差，不是策略收益。成本按固定比例估算，未模拟滑点、停牌、涨跌停和融券限制。",
              "- 样本外只有一段，不是滚动检验。重复查看同一段样本外会逐渐失去意义。",
              "- 显著性校正只统计本机记录过的尝试，不包括在其他环境中检验过的公式。",
              "- 仅用于研究流程与历史对照，不构成投资建议。", ""]
    return "\n".join(lines)
