"""Dataset catalog that coordinates providers and fields."""

from __future__ import annotations

from pathlib import Path

from alpha_agent.datasets.base import DataProvider, FieldMetadata
from alpha_agent.datasets.providers.csv_provider import CSVProvider
from alpha_agent.datasets.providers.sample_provider import SampleProvider
from alpha_agent.datasets.providers.yfinance_provider import YFinanceProvider


class DataCatalog:
    """Registry for available dataset providers and fields."""

    def __init__(self, providers: list[DataProvider] | None = None) -> None:
        self.providers: dict[str, DataProvider] = {}
        for provider in providers or [SampleProvider(), YFinanceProvider()]:
            self.register(provider)

    def register(self, provider: DataProvider) -> None:
        self.providers[provider.name] = provider

    def add_csv_provider(self, path: str | Path) -> CSVProvider:
        provider = CSVProvider(path)
        self.register(provider)
        return provider

    def list_providers(self) -> list[str]:
        return sorted(self.providers)

    def get_provider(self, name: str) -> DataProvider:
        if name not in self.providers:
            raise ValueError(f"Unknown provider: {name}. Available: {self.list_providers()}")
        return self.providers[name]

    def list_fields(self, provider_name: str | None = None) -> list[FieldMetadata]:
        providers = [self.get_provider(provider_name)] if provider_name else self.providers.values()
        fields: list[FieldMetadata] = []
        for provider in providers:
            fields.extend(provider.list_fields())
        return fields

    def match_fields(self, requested_fields: list[str], provider_name: str = "sample") -> dict:
        available = {field.field: field for field in self.get_provider(provider_name).list_fields()}
        available_names = set(available)
        missing = [field for field in requested_fields if field not in available_names]
        suggested_sources = {
            field: [meta.source for meta in self.list_fields() if meta.field == field]
            for field in missing
        }
        return {
            "available_fields": sorted(available_names),
            "matched_fields": [field for field in requested_fields if field in available_names],
            "missing_fields": missing,
            "suggested_sources": suggested_sources,
        }
