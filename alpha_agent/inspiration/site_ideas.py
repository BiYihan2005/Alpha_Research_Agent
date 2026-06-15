"""Generate IdeaCards from source registry entries without crawling."""

from __future__ import annotations

import hashlib

from alpha_agent.inspiration.idea_card import IdeaCard
from alpha_agent.inspiration.source_registry import SourceRegistry
from alpha_agent.llm.base import LLMClient


def idea_from_site(source_name: str, llm: LLMClient | None = None, mock: bool = True) -> IdeaCard | None:
    """Create an IdeaCard from a registered site name or hint."""
    source = SourceRegistry().get(source_name)
    if not source:
        return None
    idea_id = "site_" + hashlib.md5(source["name"].encode("utf-8")).hexdigest()[:8]
    if llm and not mock:
        payload = llm.generate_json(
            "Generate one factor research IdeaCard from this source hint. Do not crawl the web.",
            str(source),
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
        return IdeaCard(idea_id=idea_id, source_type="site", source_name=source["name"], **payload)
    return IdeaCard(
        idea_id=idea_id,
        source_type="site",
        source_name=source["name"],
        title=f"{source['name']} 灵感：{source.get('hint', '量化研究')}",
        summary=f"基于 {source['name']} 的来源 hint：{source.get('hint', '')}",
        hypothesis="横截面价量结构可能包含短期反转、趋势质量或拥挤交易信息。",
        variables=["close", "volume", "return"],
        factor_family="site_inspired_price_volume",
        expected_direction="negative",
        horizon="5d",
        candidate_formula_templates=[
            "-rank(ts_delta(close, 5)) * rank(ts_rank(volume, 20))",
            "-rank(ts_corr(return, volume, 10))",
        ],
        risk_notes=["站点仅作为灵感来源，V0.5 不自动爬虫", "需要本地数据字段可用性检查"],
    )
