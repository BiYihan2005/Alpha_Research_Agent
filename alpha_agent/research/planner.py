"""Turn a question into a plan: hypothesis, open choices and candidate formulas.

Two planners share one output format. ``RulePlanner`` fills fixed templates and
says so. ``LLMPlanner`` asks a model. Neither can skip anything downstream.
"""

from __future__ import annotations

from alpha_agent.agents.formula_agent import FormulaAgent
from alpha_agent.agents.hypothesis_agent import HypothesisAgent
from alpha_agent.dsl.validator import validate_formula
from alpha_agent.research.intent import parse_question

WORDS = {
    "surge": "成交量明显高于自身均值", "shrink": "成交量明显低于自身均值",
    "weak": "价格涨幅落后", "down": "价格跌幅较大", "up": "价格涨幅较大",
    "low": "收益波动较小", "high": "收益波动较大",
}
MECHANISM = {
    ("surge", "weak"): "大量成交没有推动价格上行，可能说明卖方在持续供给筹码，买盘被消化。",
    ("surge", "up"): "放量上涨可能来自新信息扩散，也可能来自短期追捧。两种解释预测的方向相反。",
    ("surge", "down"): "放量下跌可能是恐慌性抛售，短期流动性冲击之后价格可能修复。",
    ("shrink", "down"): "下跌时成交萎缩，可能说明主动卖盘在减少。",
    ("shrink", "up"): "上涨时成交没有跟上，趋势可能缺少新增买盘确认。",
}


class PlanError(ValueError):
    """The question cannot be turned into something testable."""


def choice(key: str, question: str, why: str, options: list[tuple], selected, required: bool = False) -> dict:
    return {"key": key, "question": question, "why": why, "selected": selected, "required": required,
            "options": [{"value": v, "label": label} for v, label in options]}


def manual_plan(question: str, answers: dict, formula: str, title: str | None = None) -> dict:
    """The user supplies the formula. Direction still has to be declared first."""
    outcome, horizon = answers.get("outcome"), int(answers.get("horizon") or parse_question(question)["horizon"] or 5)
    result = {"higher": "跑赢", "lower": "跑输"}.get(outcome)
    plan = {
        "status": "ready" if outcome else "needs_input", "source": "用户填写", "question": question, "intent": {"horizon": horizon}, "notes": [],
        "choices": [choice("outcome", "公式数值越高的股票，你预期之后表现如何？", "方向必须在看到结果之前确定。", [("lower", "跑输"), ("higher", "跑赢")], outcome, required=True),
                    choice("horizon", "看之后多少个交易日？", "从次日开盘算起。", [(1, "1 日"), (5, "5 日"), (10, "10 日"), (20, "20 日")], horizon)],
        "hypothesis": None, "candidates": [], "horizon": horizon,
    }
    if outcome:
        plan["hypothesis"] = {"statement": f"公式数值越高的股票，未来 {horizon} 个交易日越可能{result}同期其他股票。", "mechanism": "由用户提供公式，没有填写机制。",
                              "falsify": f"RankIC 方向不为{'正' if outcome == 'higher' else '负'}、强度不足或样本外不成立。"}
        plan["candidates"] = [{"name": "manual", "title": title or "自定义公式", "formula": formula, "logic": "直接检验用户给出的公式。", "role": "candidate",
                               "direction": 1 if outcome == "higher" else -1, "controls": {}, "source": "用户填写"}]
    return plan


class RulePlanner:
    """Deterministic templates for price, volume and volatility questions."""

    source = "规则模板"

    def plan(self, question: str, answers: dict, **_context) -> dict:
        intent = parse_question(question)
        for key in ("volume", "price", "volatility"):
            if answers.get(key):
                intent[key] = answers[key]
        if intent["negated"]:
            raise PlanError(f"“{intent['negated']}”有歧义：可能指相反的情况，也可能只是正常水平。请换成肯定说法，例如“缩量”“滞涨”或“下跌”。")
        if not any(intent[k] for k in ("volume", "price", "volatility")):
            raise PlanError("没有识别出可以计算的现象。目前能理解成交量放大或萎缩、价格上涨、下跌或滞涨、波动大小。"
                            "可以这样写：“放量但涨不动的股票，未来 5 日会跑输吗？”也可以直接填写公式。")
        horizon = int(answers.get("horizon") or intent["horizon"] or 5)
        if horizon not in (1, 5, 10, 20):
            raise PlanError(f"预测期 {horizon} 日暂不支持。请选择 1、5、10 或 20 个交易日。")
        lookback = int(answers.get("lookback") or intent["lookback"] or 5)
        if not 2 <= lookback <= 60:
            raise PlanError("回看期须在 2 到 60 个交易日之间。")
        base = int(answers.get("volume_base") or 20)

        outcome = answers.get("outcome") or intent["outcome"]
        guess = None
        if intent["reversal"] and not outcome:
            guess = outcome = "higher" if intent["price"] == "down" else "lower"
        choices = [choice(
            "outcome", "你预期这类股票之后相对其他股票表现如何？",
            ("“反转”可以指转跌，也可以指转涨。这里按“之后跑输其他股票”理解。" if guess == "lower" else
             "“反转”可以指转跌，也可以指转涨。这里按“之后跑赢其他股票”理解。" if guess else
             "问题里用了否定说法，请直接选定你要检验的方向。" if intent["denied"] else
             "方向必须在看到结果之前确定，否则任何结果都能解释成“成立”。"),
            [("lower", "跑输"), ("higher", "跑赢")], outcome, required=True)]
        choices.append(choice("horizon", "看之后多少个交易日？", "从次日开盘算起，避免用收盘价成交。",
                              [(1, "1 日"), (5, "5 日"), (10, "10 日"), (20, "20 日")], horizon))
        if intent["price"] or intent["volatility"]:
            choices.append(choice("lookback", "用过去多少日衡量价格？" if intent["price"] else "用过去多少日衡量波动？",
                                  "窗口越短越灵敏，也越容易受单日噪声影响。",
                                  sorted({(n, f"{n} 日") for n in (3, 5, 10, 20, lookback)}), lookback))
        if intent["volume"]:
            choices.append(choice("volume_base", "成交量和多长的均值比较？", "每只股票只和自己的历史比，避免大盘股总是排在前面。",
                                  [(10, "10 日"), (20, "20 日"), (60, "60 日")], base))

        condition = "，且".join(WORDS[intent[k]] for k in ("volume", "price", "volatility") if intent[k])
        plan = {
            "status": "ready" if outcome else "needs_input", "source": self.source, "question": question,
            "intent": {**intent, "horizon": horizon, "lookback": lookback}, "choices": choices,
            "hypothesis": None, "candidates": [], "horizon": horizon,
            "notes": [f"问题提到的“{'、'.join(intent['ignored'])}”没有用上：当前数据没有对应字段或规则。"] if intent["ignored"] else [],
        }
        if outcome:
            result = "跑赢" if outcome == "higher" else "跑输"
            plan["hypothesis"] = {
                "statement": f"{condition}的股票，未来 {horizon} 个交易日会{result}同期其他股票。",
                "mechanism": MECHANISM.get((intent["volume"], intent["price"]), "没有预设机制，本轮只检验是否存在稳定的排序关系。"),
                "falsify": f"RankIC 方向不为{'正' if outcome == 'higher' else '负'}、强度不足、样本外不成立"
                           + ("，或合并条件并不比单个条件多出信息，都算不支持。" if intent["volume"] and intent["price"] else "，都算不支持。"),
            }
            plan["candidates"] = self.candidates(intent, lookback, base, 1 if outcome == "higher" else -1)
        return plan

    @staticmethod
    def candidates(intent: dict, n: int, base: int, direction: int) -> list[dict]:
        def item(name, title, formula, logic, role="candidate", controls=None):
            return {"name": name, "title": title, "formula": formula, "logic": logic, "role": role,
                    "direction": direction, "controls": controls or {}, "source": RulePlanner.source}

        volume = price = None
        if intent["volume"]:
            ratio = f"rank(volume / ts_mean(volume, {base}))"
            volume = ratio if intent["volume"] == "surge" else f"(1 - {ratio})"
        if intent["price"]:
            gain = f"rank(close / ts_delay(close, {n}))"
            price = gain if intent["price"] == "up" else f"(1 - {gain})"
        parts = []
        if intent["volatility"]:
            spread = f"rank(ts_std_dev(return, {max(n, 5)}))"
            parts.append(item("volatility", "波动水平", spread if intent["volatility"] == "high" else f"1 - {spread}", "按近期日收益的标准差排序。"))
        if volume and price:
            controls = {"只看成交量": volume, "只看价格": price}
            parts.append(item("joint", "量价同时满足", f"{volume} * {price}", "两个排名相乘，只有两个条件都明显时分数才高。", controls=controls))
            if intent["price"] == "weak":
                parts.append(item("upper_shadow", "放量且冲高回落" if intent["volume"] == "surge" else "缩量且冲高回落",
                                  f"{volume} * rank((high - close) / (high - low))",
                                  "换一种方式衡量“涨不动”：当天冲高后收在低位。", controls={"只看成交量": volume}))
            else:
                smooth = f"rank(ts_mean(volume, 3) / ts_mean(volume, {base}))"
                smooth = smooth if intent["volume"] == "surge" else f"(1 - {smooth})"
                parts.append(item("joint_smooth", "量价同时满足（3 日均量）", f"{smooth} * {price}",
                                  "用 3 日均量代替单日成交量，检查结论是否依赖某一天。", controls={"只看成交量": smooth, "只看价格": price}))
            parts.append(item("volume_only", "对照：只看成交量", volume, "去掉价格条件。", role="control"))
            parts.append(item("price_only", "对照：只看价格", price, "去掉成交量条件。", role="control"))
        elif volume:
            parts.append(item("volume", "成交量变化", volume, "当日成交量与自身均值之比。"))
        elif price:
            parts.append(item("price", "价格变化", price, f"过去 {n} 日涨跌幅的排名。"))
            move = f"rank(ts_mean(return, {n}) / ts_std_dev(return, {max(n, 5)}))"
            parts.append(item("price_scaled", "波动调整后的价格变化", move if intent["price"] == "up" else f"(1 - {move})",
                              "用自身波动归一，避免高波动股票总是排在两端。"))
        return parts


class LLMPlanner:
    """Hypothesis and formulas come from a model; legality is still checked locally."""

    def __init__(self, llm) -> None:
        self.llm = llm
        self.source = llm.label

    def plan(self, question: str, answers: dict, *, fields: list[str], related: list[dict], hint: str | None = None) -> dict:
        horizon = int(answers.get("horizon") or parse_question(question)["horizon"] or 5)
        thesis = HypothesisAgent(self.llm).run(question, horizon=horizon, answers=answers, related=related, hint=hint)
        outcome = answers.get("outcome") or thesis["outcome"]
        choices = [
            choice("outcome", "你预期这类股票之后相对其他股票表现如何？", "模型给出的方向需要你确认。看到结果后再改方向，等于换了一个假设。",
                   [("lower", "跑输"), ("higher", "跑赢")], outcome, required=True),
            choice("horizon", "看之后多少个交易日？", "从次日开盘算起。", [(1, "1 日"), (5, "5 日"), (10, "10 日"), (20, "20 日")], horizon),
        ]
        plan = {"status": "ready" if outcome else "needs_input", "source": self.source, "question": question, "intent": {"horizon": horizon},
                "choices": choices, "hypothesis": None, "candidates": [], "horizon": horizon, "notes": []}
        if not outcome:
            return plan
        plan["hypothesis"] = {k: thesis[k] for k in ("statement", "mechanism", "falsify")}
        direction = 1 if outcome == "higher" else -1
        agent = FormulaAgent(self.llm)
        drafts = agent.run(plan["hypothesis"], outcome=outcome, horizon=horizon, fields=fields, related=related)
        broken = [d for d in drafts if not validate_formula(d["formula"])["ok"]]
        if broken:  # One repair round. Whatever is still illegal is kept and shown as rejected.
            errors = [{**d, "error": validate_formula(d["formula"])["error"]} for d in broken]
            repaired = agent.repair(errors, fields=fields)
            plan["repairs"] = [{"formula": e["formula"], "error": e["error"]} for e in errors]
            drafts = [d for d in drafts if d not in broken] + (repaired or broken)
        plan["candidates"] = [{**d, "role": "candidate", "direction": direction, "controls": {}, "source": self.source} for d in drafts[:5]]
        return plan
