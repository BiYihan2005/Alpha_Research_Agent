"""Operator metadata registry for the local WorldQuant-style DSL."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from alpha_agent.dsl.aliases import ALIASES, canonical_operator_name


class UnsupportedOperatorError(ValueError):
    """Raised when a formula uses metadata-only operators."""


@dataclass(frozen=True)
class OperatorSpec:
    """One operator metadata row."""

    name: str
    category: str
    signature: str
    description: str
    implemented: bool
    aliases: tuple[str, ...]
    implementation: str | None
    input_type: str
    output_type: str
    min_args: int
    max_args: int
    window_args: tuple[tuple[str, int], ...] = ()  # (keyword, zero-based position)


@lru_cache(maxsize=1)
def load_operator_registry() -> dict[str, OperatorSpec]:
    """Load operator registry and include aliases as lookup keys."""
    path = Path(__file__).with_name("operator_registry.json")
    rows = json.loads(path.read_text(encoding="utf-8"))
    registry: dict[str, OperatorSpec] = {}
    for row in rows:
        spec = OperatorSpec(
            name=row["name"],
            category=row["category"],
            signature=row["signature"],
            description=row["description"],
            implemented=bool(row["implemented"]),
            aliases=tuple(row.get("aliases", [])),
            implementation=row.get("implementation"),
            input_type=row["input_type"],
            output_type=row["output_type"],
            min_args=int(row["min_args"]),
            max_args=int(row["max_args"]),
            window_args=tuple(row.get("window_args", {}).items()),
        )
        registry[spec.name] = spec
        for alias in spec.aliases:
            registry[alias] = spec
    for alias, canonical in ALIASES.items():
        if canonical in registry:
            registry[alias] = registry[canonical]
    return registry


def get_operator(name: str) -> OperatorSpec | None:
    """Return metadata for name or alias."""
    registry = load_operator_registry()
    return registry.get(name) or registry.get(canonical_operator_name(name))


def list_operators(implemented: bool | None = None) -> list[OperatorSpec]:
    """List canonical operators, optionally filtered by implementation status."""
    specs = {spec.name: spec for spec in load_operator_registry().values()}.values()
    if implemented is None:
        return sorted(specs, key=lambda item: (item.category, item.name))
    return sorted([spec for spec in specs if spec.implemented is implemented], key=lambda item: (item.category, item.name))


def operator_coverage(used: list[str]) -> dict:
    """Summarize which used operators are supported in V0.5."""
    unsupported = []
    implemented = []
    for name in used:
        spec = get_operator(name)
        if not spec:
            unsupported.append(name)
        elif spec.implemented:
            implemented.append(spec.name)
        else:
            unsupported.append(spec.name)
    return {"implemented": sorted(set(implemented)), "unsupported": sorted(set(unsupported))}
