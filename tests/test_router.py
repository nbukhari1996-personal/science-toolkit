"""Routing a free-text query to the tool that can answer it."""

from decimal import Decimal

import pytest

from tools import router


def routed(query, mode="text"):
    route = router.route(query, mode)
    return (route.tool, route.values) if route else None


# --- unit conversions ---

@pytest.mark.parametrize(
    "query, value, from_unit, to_unit",
    [
        ("5 ft to m", "5", "ft", "m"),
        ("5 in to cm", "5", "in", "cm"),  # "in" the unit, then "to"
        ("2 in in cm", "2", "in", "cm"),
        ("100 degC in degF", "100", "degC", "degF"),
        ("60 mph in km/h", "60", "mph", "km/h"),
        ("convert 3.5 kg to lb", "3.5", "kg", "lb"),
        ("1e3 m -> km", "1e3", "m", "km"),
        ("12 feet into meters?", "12", "feet", "meters"),
    ],
)
def test_unit_conversions(query, value, from_unit, to_unit):
    tool, values = routed(query)
    assert tool == "unit-converter"
    assert values == {"value": Decimal(value), "category": "advanced",
                      "from_unit": from_unit, "to_unit": to_unit}


def test_incompatible_units_still_go_to_the_converter():
    # it's clearly a conversion request; the converter explains why it can't be done
    assert routed("5 kg to m")[0] == "unit-converter"


# --- constants ---

@pytest.mark.parametrize(
    "query",
    ["speed of light", "Speed of light", "the speed of light", "Planck's constant",
     "planck constant", "Avogadro's number", "gravitational constant", "electron mass",
     "fine structure constant", "what is the Boltzmann constant?", "speed of lihgt"],
)
def test_constants(query):
    tool, values = routed(query)
    assert tool == "physical-constants" and values == {"name": query}


# --- maths ---

@pytest.mark.parametrize(
    "query, operation, extra",
    [
        ("x^2 - 5x + 6 = 0", "solve", {}),
        ("2^10 + 1", "evaluate", {}),
        ("sin(x)^2 + cos(x)^2", "simplify", {}),
        ("derivative of sin(x)^2", "differentiate", {}),
        ("d/dx x^3", "differentiate", {}),
        ("integrate x^2 from 0 to 3", "integrate", {"lower": "0", "upper": "3"}),
        ("integral of x e^x", "integrate", {}),
        ("solve x^2 = 2", "solve", {}),
        ("factor x^4 - 1", "factor", {}),
        ("expand (x+1)^3", "expand", {}),
        ("what is 2 + 2", "evaluate", {}),
        ("x++1", "simplify", {}),  # broken maths still goes to the engine, which points at it
    ],
)
def test_maths(query, operation, extra):
    tool, values = routed(query)
    assert tool == "math-engine"
    assert values["operation"] == operation
    assert {k: values[k] for k in extra} == extra


def test_math_mode_sends_latex_straight_to_the_engine():
    tool, values = routed(r"\int_{0}^{\pi}\sin x\,\mathrm{d}x", mode="math")
    assert tool == "math-engine" and values["operation"] == "evaluate"
    assert values["expression"] == r"\int_{0}^{\pi}\sin x\,\mathrm{d}x"


def test_math_mode_skips_other_detectors():
    assert routed("5 ft to m", mode="math")[0] == "math-engine"


# --- not recognised ---

@pytest.mark.parametrize("query", ["hello world", "what is the meaning of life",
                                   "convert bananas", "", "   "])
def test_unrecognised(query):
    assert routed(query) is None


# --- registry ---

def test_detectors_run_in_priority_order_and_new_ones_plug_in(monkeypatch):
    monkeypatch.setattr(router, "_detectors", list(router._detectors))

    @router.detector("greeting", priority=1, examples=("hello there",))
    def greet(query, mode):
        return router.Route("unit-converter", {}, "Greeting") if query == "hello world" else None

    assert routed("hello world") == ("unit-converter", {})
    assert routed("5 ft to m")[0] == "unit-converter"  # others still work
    assert "hello there" in router.examples(limit=100)


def test_examples_are_mixed_across_subjects():
    first = router.examples(limit=3)
    assert {router.route(q).tool for q in first} == {"unit-converter", "physical-constants",
                                                     "math-engine"}
