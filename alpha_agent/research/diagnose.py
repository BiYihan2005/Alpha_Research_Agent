"""Explain a finished run and propose what to try next.

Everything here is derived from recorded checks. The proposals open a new run with
its own record; they never edit an old one.
"""

from __future__ import annotations

STATUS = {
    "passed": "通过", "failed": "未通过", "insufficient": "证据不足", "illegal": "公式不合法",
    "compute_failed": "无法计算", "control": "对照", "pending": "等待", "error": "执行出错",
}
# The first failed check in this order is reported as the main cause.
CAUSES = {
    "direction": "方向和假设相反。",
    "strength": "RankIC 未达到最低强度。",
    "significance": "结果不能排除偶然因素。",
    "increment": "组合条件未提供额外信息。",
    "redundancy": "与已通过的因子高度相关。",
    "complexity": "公式过于复杂，难以解释，也容易过拟合。",
    "out_sample": "样本内检查通过，样本外检验未达到标准。",
    "sample": "标的数量或交易日数未达到最低标准，无法得出结论。",
    "out_sample_size": "样本外交易日数不足。",
}


def stages(result: dict) -> list[dict]:
    """Where the candidate got to. States: ok, bad, open (measured, not judged), none (not reached)."""
    status, checks = result["status"], result.get("checks") or []
    inside = [c for c in checks if not c["id"].startswith("out_sample")]
    outside = [c for c in checks if c["id"].startswith("out_sample")]
    judged = lambda items: "bad" if any(not c["passed"] for c in items) else "ok"
    legal = "bad" if status == "illegal" else "ok"
    computed = "none" if legal == "bad" else "bad" if status in ("compute_failed", "error") else "ok"
    measured = "none" if computed != "ok" else "open" if status == "control" else judged(inside)
    held = "none" if not outside or not result.get("out_sample") else judged(outside)
    return [{"id": "legal", "label": "公式合法", "state": legal}, {"id": "compute", "label": "可计算、无泄漏", "state": computed},
            {"id": "inside", "label": "样本内", "state": measured}, {"id": "outside", "label": "样本外", "state": held}]


def reason(result: dict) -> str:
    """One sentence saying why a candidate ended where it did."""
    if result["status"] in ("illegal", "compute_failed", "error"):
        return result["error"]
    if result["status"] == "control":
        return "对照项，仅用于判断组合条件的增量，不参与评选。"
    broken = {c["id"]: c for c in result["checks"] if not c["passed"]}
    if not broken:
        return "所有检查均通过，包括样本外。"
    main = next(k for k in CAUSES if k in broken)
    check = broken[main]
    need = check["need"]
    return f"{CAUSES[main]}{check['value']}，要求{'' if '一' <= need[0] <= '龥' else ' '}{need}。"


def conclude(record: dict) -> dict:
    """Headline for the whole run."""
    tested = [r for r in record["results"] if r["role"] == "candidate"]
    count = {s: sum(r["status"] == s for r in tested) for s in STATUS}
    judged = count["passed"] + count["failed"] + count["insufficient"]
    kind = record["dataset"]["kind"]
    if not judged:
        return {"level": "none", "title": "没有得到可评估的候选", "text": "所有候选都在计算之前或计算中被拦下，请看每条的原因。"}
    if count["passed"]:
        note = {"synthetic": "数据为合成数据，结果仅说明系统能够识别植入的规律，不代表真实市场。",
                "api": "结果基于真实历史行情。标的为事后选取，判定未计入交易成本，不能作为可盈利的策略。"}.get(kind, "还需要在更大的股票池中复核，并考虑实际交易条件。")
        rest = judged - count["passed"]
        return {"level": "passed", "title": f"{judged} 个候选中有 {count['passed']} 个通过全部检验",
                "text": (f"另外 {rest} 个没有通过。" if rest else "") + note}
    if count["insufficient"]:
        return {"level": "insufficient", "title": "证据不足，不能下结论", "text": "数据规模达不到最低要求。下列数值仅供参考，不能作为支持或反对假设的依据。"}
    return {"level": "failed", "title": "这轮检验不支持这个假设",
            "text": "没有候选通过全部检验。该结果不能证明规律不存在，仅说明在当前数据和规则下证据不足。"}


def suggest(record: dict) -> list[dict]:
    """Concrete next steps. ``patch`` pre-fills the next plan."""
    out: list[dict] = []
    answers = record["answers"]
    seen: set[str] = set()

    def add(key: str, title: str, why: str, patch: dict | None = None) -> None:
        if key not in seen:
            seen.add(key)
            out.append({"id": key, "title": title, "why": why, "patch": patch})

    tested = [r for r in record["results"] if r["role"] == "candidate" and r.get("checks")]
    lead = next((r for r in tested if r["status"] == "passed"), tested[0] if tested else None)
    if lead is None:
        add("rewrite", "改写公式后重新检验", "本轮没有候选走到评估这一步。")
        return out
    broken = {c["id"] for c in lead["checks"] if not c["passed"]}
    if "sample" in broken:
        add("data", "检查标的数量和有效天数", "样本过小，少量观测就可能改变结果。可换用内置的 30 只 A 股，或导入覆盖更多标的和日期的 CSV。")
    if "direction" in broken and lead["in_sample"]["rank_ic"] is not None:
        other = "higher" if answers["outcome"] == "lower" else "lower"
        add("flip", f"把“{'跑赢' if other == 'higher' else '跑输'}”作为新假设登记", "改方向会留下新记录，但相同公式不重复计数。看过结果才提出的假设，需要另找未看过的数据验证。",
            {"answers": {**answers, "outcome": other}})
    if "increment" in broken and "strength" not in broken:
        weakest = max(lead["in_sample"]["increments"], key=lambda r: r["p"] if r["p"] is not None else 1)
        add("simplify", f"单独检验“{weakest['without']}”", "组合条件未提供额外信息，应优先采用更简单的公式。",
            {"formula": lead["controls"][weakest["without"]], "title": weakest["without"]})
    if broken & {"strength", "significance"} and "direction" not in broken:
        back = int(answers.get("lookback") or 5)
        new = 10 if back != 10 else 20
        add("window", f"改用 {new} 日回看期再试一次", "只改一个参数，便于判断差别来自哪里。每多试一次，显著性门槛都会更严。", {"answers": {**answers, "lookback": new}})
    if "out_sample" in broken:
        add("stop", "停止调整参数", "样本外检验已经完成。继续根据其结果调整参数，会使样本外失去独立性。建议在 RankIC 走势中查看关系减弱的时间。")
    if lead["status"] == "passed" and record["dataset"]["kind"] == "synthetic":
        add("null", "在“没有规律”的合成市场上重跑", "同一公式在这里应当不通过。如果也通过，说明检验太松。", {"dataset": "null"})
        add("break", "在“规律中途消失”的合成市场上重跑", "看样本外检验能否拦下已经失效的规律。", {"dataset": "break"})
    return out[:4]
