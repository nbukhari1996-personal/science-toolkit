"""Tool registry. Tools add themselves with @register; autodiscover() imports tools/<domain>/*.py."""

import importlib
import pkgutil

_tools = {}


def register(cls):
    tool = cls()
    if tool.slug in _tools:
        raise ValueError(f"Duplicate tool slug: {tool.slug!r}")
    _tools[tool.slug] = tool
    return cls


def get(slug):
    return _tools[slug]


def all_by_domain():
    domains = {}
    for tool in sorted(_tools.values(), key=lambda t: (t.domain, t.name)):
        domains.setdefault(tool.domain, []).append(tool)
    return domains


def autodiscover():
    import tools

    for domain in pkgutil.iter_modules(tools.__path__):
        if not domain.ispkg:
            continue
        package = importlib.import_module(f"tools.{domain.name}")
        for module in pkgutil.iter_modules(package.__path__):
            importlib.import_module(f"tools.{domain.name}.{module.name}")
