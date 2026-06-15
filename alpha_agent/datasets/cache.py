"""Small filesystem cache helper for provider outputs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


class CacheStore:
    """CSV cache rooted under a directory."""

    def __init__(self, root: str | Path = "data/cache") -> None:
        self.root = Path(root)

    def path_for(self, key: str) -> Path:
        """Return normalized cache path for a key."""
        safe = key.replace("/", "_").replace(" ", "_")
        return self.root / f"{safe}.csv"

    def exists(self, key: str) -> bool:
        return self.path_for(key).exists()

    def load(self, key: str) -> pd.DataFrame:
        return pd.read_csv(self.path_for(key))

    def save(self, key: str, df: pd.DataFrame) -> Path:
        path = self.path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
        return path
