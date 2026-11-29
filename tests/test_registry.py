import pytest

from tools import registry
from tools.base import Tool
from tools.units.unit_converter import UnitConverter


@pytest.fixture
def empty_registry(monkeypatch):
    monkeypatch.setattr(registry, "_tools", {})


def make_tool(slug, domain="math", name="Example"):
    return type("Example", (Tool,), {"slug": slug, "domain": domain, "name": name, "summary": ""})


def test_register_and_get(empty_registry):
    registry.register(make_tool("example"))
    assert registry.get("example").slug == "example"


def test_duplicate_slug_is_rejected(empty_registry):
    registry.register(make_tool("example"))
    with pytest.raises(ValueError, match="Duplicate"):
        registry.register(make_tool("example"))


def test_unknown_slug_raises_key_error(empty_registry):
    with pytest.raises(KeyError):
        registry.get("missing")


def test_all_by_domain_groups_and_sorts(empty_registry):
    registry.register(make_tool("b", "physics", "Beta"))
    registry.register(make_tool("a", "physics", "Alpha"))
    registry.register(make_tool("c", "math", "Gamma"))
    grouped = registry.all_by_domain()
    assert list(grouped) == ["math", "physics"]
    assert [t.name for t in grouped["physics"]] == ["Alpha", "Beta"]


def test_autodiscover_found_unit_converter():
    # Django calls autodiscover() at startup via ToolsConfig.ready().
    assert isinstance(registry.get("unit-converter"), UnitConverter)
