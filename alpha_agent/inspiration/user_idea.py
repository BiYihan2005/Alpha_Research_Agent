"""Turn user natural-language ideas into IdeaCards."""

from __future__ import annotations

import hashlib

from alpha_agent.inspiration.idea_card import IdeaCard
from alpha_agent.llm.base import LLMClient


def idea_from_user_text(text: str, llm: LLMClient | None = None, mock: bool = True) -> IdeaCard:
    """Create an IdeaCard from a user idea, optionally through an LLM."""
    idea_id = "user_" + hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
    if llm and not mock:
        payload = llm.generate_json(
            "Convert the user factor idea into one IdeaCard JSON.",
            text,
            {
                "title": "string",
                "summary": "string",
                "hypothesis": "string",
                "variables": ["string"],
                "factor_family": "string",
                "expected_direction": "positive|negative",
                "horizon": "string",
                "candidate_formula_templates": ["string"],
                "risk_notes": ["string"],
            },
        )
        return IdeaCard(idea_id=idea_id, source_type="user", source_name="user_input", **payload)
    return IdeaCard(
        idea_id=idea_id,
        source_type="user",
        source_name="user_input",
        title="用户观点：价量背离",
        summary=text,
        hypothesis="成交量变化与价格变化不同步时，可能反映趋势质量或资金行为异常。",
        variables=["close", "volume", "return"],
        factor_family="price_volume_divergence",
        expected_direction="negative",
        horizon="5d",
        candidate_formula_templates=[
            "-rank(ts_delta(close, 5)) * rank(ts_mean(volume, 20))",
            "rank(ts_delta(volume, 5)) - rank(ts_delta(close, 5))",
        ],
        risk_notes=["避免未来函数", "检查换手率", "检查行业和市值暴露"],
    )
