"""Route a free-text query from the homepage to the tool that can answer it.

Detectors are registered by the tools themselves (e.g. tools/units/unit_converter.py):

    @router.detector("units", priority=10, examples=("5 ft to m",))
    def detect(query, mode):
        return router.Route("unit-converter", {...}, "Unit conversion") or None

They run in priority order (lowest first); the first Route wins. `mode` is "text" for
the plain box, or "math" when the query is LaTeX from the maths editor; detectors only
see the modes they registered for. A new subject plugs in by registering a detector.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import zip_longest


@dataclass(frozen=True)
class Route:
    tool: str  # registry slug of the tool that answers
    values: dict  # keyword arguments for that tool's compute()
    description: str  # what the query was read as, shown above the answer
    redirect: str | None = None  # a page that shows the answer better; opened instead


@dataclass(order=True)
class _Detector:
    priority: int
    name: str
    detect: Callable[[str, str], Route | None] = field(compare=False)
    modes: tuple[str, ...] = field(compare=False)
    examples: tuple[str, ...] = field(compare=False)


_detectors: list[_Detector] = []


def detector(name, priority=50, modes=("text",), examples=()):
    def register(function):
        _detectors.append(_Detector(priority, name, function, tuple(modes), tuple(examples)))
        _detectors.sort()
        return function

    return register


def route(query, mode="text"):
    query = query.strip()
    if not query:
        return None
    for d in _detectors:
        if mode in d.modes and (found := d.detect(query, mode)) is not None:
            return found
    return None


def examples(limit=6):
    """Example queries, alternating between subjects."""
    per_detector = [d.examples for d in _detectors if d.examples]
    mixed = [q for group in zip_longest(*per_detector) for q in group if q]
    return mixed[:limit]
