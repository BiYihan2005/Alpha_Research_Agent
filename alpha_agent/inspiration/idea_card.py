"""IdeaCard schema."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


@dataclass
class IdeaCard:
    """Standard representation of a factor research inspiration."""

    idea_id: str
    source_type: str
    source_name: str
    title: str
    summary: str
    hypothesis: str
    variables: list[str]
    factor_family: str
    expected_direction: str
    horizon: str
    candidate_formula_templates: list[str]
    risk_notes: list[str]
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        """Serialize as a plain dict."""
        return asdict(self)
