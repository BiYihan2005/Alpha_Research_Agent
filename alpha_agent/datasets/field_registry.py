"""Field registry helpers."""

from __future__ import annotations

from alpha_agent.datasets.base import FieldMetadata


def default_ohlcv_fields(source: str, region: str = "synthetic") -> list[FieldMetadata]:
    """Create standard OHLCV field metadata rows."""
    rows = [
        ("open", "Daily open price", "Matrix", "daily", "OHLCV", True),
        ("high", "Daily high price", "Matrix", "daily", "OHLCV", True),
        ("low", "Daily low price", "Matrix", "daily", "OHLCV", True),
        ("close", "Daily close price", "Matrix", "daily", "OHLCV", True),
        ("volume", "Daily trading volume", "Matrix", "daily", "OHLCV", True),
        ("amount", "Daily traded amount", "Matrix", "daily", "OHLCV", True),
        ("vwap", "Daily volume-weighted average price", "Matrix", "daily", "OHLCV", True),
        ("return", "Daily close-to-close return", "Matrix", "daily", "Derived", True),
        ("market_cap", "Market capitalization", "Matrix", "daily", "Reference", False),
        ("industry", "Industry classification", "Group", "daily", "Reference", False),
    ]
    return [
        FieldMetadata(
            field=field,
            description=description,
            type=field_type,
            frequency=frequency,
            source=source,
            region=region,
            asset_class="equity",
            coverage=coverage,
            requires_api_key=False,
            point_in_time_safe=pit_safe,
            local_column=field,
        )
        for field, description, field_type, frequency, coverage, pit_safe in rows
    ]
