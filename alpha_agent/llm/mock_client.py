"""Fixed replies for tests and offline runs.

These candidates were written by hand. They stand in for model output so the rest
of the pipeline can be exercised; they are not something a model discovered.
"""

from __future__ import annotations

from typing import Any

from alpha_agent.llm.base import LLMClient


class MockLLMClient(LLMClient):
    label = "固定模拟输入"

    hypothesis = {
        "statement": "短期上涨但成交量没有同步放大的股票，未来 5 个交易日会跑输同期其他股票。",
        "mechanism": "上涨缺少新增买盘确认，价格可能回落。",
        "falsify": "RankIC 方向不为负、样本外不成立，或成交量条件没有增量。",
        "outcome": "lower",
    }
    formulas = [
        {"name": "price_up_volume_down", "title": "价涨量缩", "logic": "涨幅排名较高且量比排名较低时，因子值较高。",
         "formula": "rank(ts_delta(close, 5) / ts_delay(close, 5)) - rank(volume / ts_mean(volume, 20))"},
        {"name": "momentum_volume_rank", "title": "价格强于量能", "logic": "价格变化与成交量位置之差。",
         "formula": "rank(ts_delta(close, 5)) - rank(ts_rank(volume, 20))"},
        {"name": "return_volume_corr", "title": "量价相关性弱", "logic": "收益率与成交量的相关性越低，因子值越高。",
         "formula": "-rank(ts_corr(return, volume, 10))"},
        {"name": "future_price", "title": "故意写错：读取未来价格", "logic": "用来确认校验器会拦下时间泄漏。",
         "formula": "rank(ts_delay(close, -5) / close)"},
    ]

    def generate_json(self, task: str, system_prompt: str, payload: dict) -> Any:
        if task == "hypothesis":
            return dict(self.hypothesis)
        if task == "formula":
            return [dict(f) for f in self.formulas]
        return []  # repair / critique: nothing to add
