"""Deterministic mock LLM client for offline demos and tests."""

from __future__ import annotations

from typing import Any

from alpha_agent.llm.base import LLMClient


class MockLLMClient(LLMClient):
    """Return stable hypothesis and formula payloads."""

    hypothesis = {
        "hypothesis": "短期价格上涨但成交量未同步放大的股票可能存在上涨质量不足，未来收益可能反转。",
        "factor_family": "price_volume_divergence",
        "variables": ["close", "volume", "return"],
        "expected_direction": "negative",
        "holding_period": "5d",
        "risk_notes": ["避免使用未来收益", "检查换手率和覆盖率"],
    }

    formulas = [
        {
            "name": "pv_divergence_001",
            "formula": "-rank(ts_delta(close, 5)) * rank(volume / ts_mean(volume, 20))",
            "logic": "价格短期上涨且成交量相对放大时可能过热反转。",
            "expected_direction": "negative",
        },
        {
            "name": "volume_dryup_002",
            "formula": "rank(ts_delta(close, 5)) - rank(ts_rank(volume, 20))",
            "logic": "价格动量强但成交量位置偏低时，上涨可能缺少确认。",
            "expected_direction": "negative",
        },
        {
            "name": "vwap_pressure_003",
            "formula": "-rank((close - vwap) / vwap) * rank(ts_mean(volume, 10))",
            "logic": "收盘价偏离均价且成交活跃可能存在短期压力。",
            "expected_direction": "negative",
        },
        {
            "name": "return_volume_corr_004",
            "formula": "-rank(ts_corr(return, volume, 10))",
            "logic": "收益与成交量同步过强可能反映短期拥挤。",
            "expected_direction": "negative",
        },
        {
            "name": "low_vol_reversal_005",
            "formula": "-rank(ts_delta(close, 3)) * rank(ts_std_dev(return, 10))",
            "logic": "短期强势且波动升高的股票可能发生回撤。",
            "expected_direction": "negative",
        },
    ]

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        return "Mock critique/report text generated for reproducible local demo."

    def generate_json(self, system_prompt: str, user_prompt: str, schema: dict[str, Any] | None = None) -> Any:
        text = (system_prompt + user_prompt).lower()
        if "formula" in text or "公式" in text:
            return self.formulas
        return self.hypothesis
