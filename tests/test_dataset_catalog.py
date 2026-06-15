from alpha_agent.datasets.catalog import DataCatalog
from alpha_agent.datasets.providers.sample_provider import SampleProvider


def test_sample_provider_lists_fields_and_loads_panel(tmp_path):
    provider = SampleProvider(tmp_path / "sample.csv")
    fields = provider.list_fields()
    assert {field.field for field in fields} >= {"open", "close", "volume", "return", "industry"}
    data = provider.load_panel()
    assert data.index.names == ["date", "asset"]
    assert "ret_fwd_5d" in data.columns


def test_data_catalog_matches_fields(tmp_path):
    catalog = DataCatalog(providers=[SampleProvider(tmp_path / "sample.csv")])
    result = catalog.match_fields(["close", "institutional_ownership"], "sample")
    assert "close" in result["matched_fields"]
    assert "institutional_ownership" in result["missing_fields"]
