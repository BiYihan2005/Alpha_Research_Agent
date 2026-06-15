"""Registry for stable inspiration sources."""

from __future__ import annotations

import json
from pathlib import Path


class SourceRegistry:
    """Read and search the local sites_55.json registry."""

    def __init__(self, path: str | Path | None = None) -> None:
        root = Path(__file__).resolve().parents[2]
        self.path = Path(path) if path else root / "sites_55.json"

    def list_sources(self) -> list[dict]:
        """Return source rows."""
        return json.loads(self.path.read_text(encoding="utf-8"))

    def search(self, query: str) -> list[dict]:
        """Search by source name, URL, or hint."""
        q = query.lower()
        return [
            item
            for item in self.list_sources()
            if q in item.get("name", "").lower()
            or q in item.get("hint", "").lower()
            or q in item.get("url", "").lower()
        ]

    def get(self, name_or_hint: str) -> dict | None:
        """Return the best matching source."""
        matches = self.search(name_or_hint)
        return matches[0] if matches else None
