from alpha_agent.inspiration.source_registry import SourceRegistry


def test_source_registry_reads_55_sites():
    registry = SourceRegistry()
    sources = registry.list_sources()
    assert len(sources) == 55
    assert registry.get("QuantPedia")["name"] == "QuantPedia"
