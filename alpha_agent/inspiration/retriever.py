"""Retrieve IdeaCards for a research loop."""

from __future__ import annotations

from alpha_agent.inspiration.idea_card import IdeaCard
from alpha_agent.inspiration.site_ideas import idea_from_site
from alpha_agent.inspiration.user_idea import idea_from_user_text
from alpha_agent.llm.base import LLMClient


def retrieve_idea_cards(
    research_goal: str,
    user_idea: str | None = None,
    site_source: str | None = None,
    llm: LLMClient | None = None,
    mock: bool = True,
) -> list[IdeaCard]:
    """Build relevant IdeaCards from user text and source registry hints."""
    cards: list[IdeaCard] = []
    if user_idea:
        cards.append(idea_from_user_text(user_idea, llm=llm, mock=mock))
    if site_source:
        card = idea_from_site(site_source, llm=llm, mock=mock)
        if card:
            cards.append(card)
    if not cards:
        cards.append(idea_from_user_text(research_goal, llm=llm, mock=True))
    return cards
