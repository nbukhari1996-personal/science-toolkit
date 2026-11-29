"""Step-by-step derivatives and integrals: the rules applied, in order, and the final result."""

import logging

import pytest
import sympy as sp
from sympy import Symbol, cos, exp, log, sin, sqrt

from tools.base import Step
from tools.math import steps as step_engine
from tools.math.math_engine import MathEngine

x = Symbol("x")
engine = MathEngine()
NO_STEPS = "Steps not available"


def run(expression, operation, **extra):
    return engine.compute(expression=expression, operation=operation, variable="x", **extra)


def rules(result):
    return [s.rule for s in result.steps if isinstance(s, Step)]


def notes(result):
    return " ".join(s for s in result.steps if isinstance(s, str))


# --- derivatives ---

@pytest.mark.parametrize(
    "expression, expected_rules, expected",
    [
        ("5", ["Constant rule"], 0),
        ("x^3", ["Power rule"], 3 * x**2),
        ("sqrt(x)", ["Power rule"], 1 / (2 * sqrt(x))),
        ("4x^2 - 3x + 7", ["Sum and difference rule", "Constant multiple and power rule",
                           "Constant multiple and power rule", "Constant rule", "Combine"], 8 * x - 3),
        ("x^2 sin(x)", ["Product rule", "Power rule", "Derivative of sin", "Combine"],
         x**2 * cos(x) + 2 * x * sin(x)),
        ("sin(x)/x", ["Quotient rule", "Derivative of sin", "Power rule", "Combine"],
         (x * cos(x) - sin(x)) / x**2),
        ("e^(2x)", ["Chain rule", "Exponential rule", "Constant multiple and power rule", "Multiply"],
         2 * exp(2 * x)),
        ("ln(x)", ["Derivative of ln"], 1 / x),
        ("atan(x^2)", ["Chain rule", "Derivative of arctan", "Power rule", "Multiply"],
         2 * x / (x**4 + 1)),
        # nested chain rule: outer cube, then sin, then the square
        ("sin(x^2)^3", ["Chain rule", "Power rule", "Chain rule", "Derivative of sin", "Power rule",
                        "Multiply", "Multiply"], 6 * x * sin(x**2) ** 2 * cos(x**2)),
    ],
)
def test_derivative_steps(expression, expected_rules, expected):
    result = run(expression, "differentiate")
    assert rules(result) == expected_rules + ["Simplify"]
    assert sp.simplify(result.answer - expected) == 0


def test_every_derivative_step_is_complete():
    for step in run("sin(x^2)^3", "differentiate").steps:
        assert isinstance(step, Step)
        assert step.rule and step.before and step.after and step.why


def test_chain_rule_names_inner_and_outer():
    chain = next(s for s in run("sin(x^2)", "differentiate").steps if s.rule == "Chain rule")
    assert "outer" in chain.why and "inner" in chain.why
    assert r"u = x^{2}" in chain.after


def test_combine_substitutes_the_pieces():
    combine = next(s for s in run("x^2 sin(x)", "differentiate").steps if s.rule == "Combine")
    assert r"\frac{d}{dx}" in combine.before and r"\frac{d}{dx}" not in combine.after


def test_simplify_is_the_last_step_even_when_nothing_changes():
    last = run("x^3", "differentiate").steps[-1]
    assert last.rule == "Simplify" and last.before == last.after


def test_logarithmic_differentiation():
    result = run("x^x", "differentiate")
    assert rules(result)[0] == "Logarithmic differentiation"
    assert sp.simplify(result.answer - x**x * (log(x) + 1)) == 0


def test_unsupported_function_still_gives_the_answer():
    result = run("abs(x)", "differentiate")
    assert NO_STEPS in notes(result) and rules(result) == []
    assert result.answer == sp.diff(sp.Abs(x), x)


def test_wrong_steps_fall_back_and_are_logged(monkeypatch, caplog):
    monkeypatch.setattr(step_engine, "derivative_steps", lambda f, var: (f, [Step("Fake", "a", "b", "c")]))
    with caplog.at_level(logging.WARNING, logger="tools.math.steps"):
        result = run("x^3", "differentiate")
    assert NO_STEPS in notes(result) and result.answer == 3 * x**2
    assert "don't match" in caplog.text


# --- integrals ---

@pytest.mark.parametrize(
    "expression, expected_rules, expected",
    [
        ("x^2", ["Power rule"], x**3 / 3),
        ("x cos(x^2)", ["Substitution", "Constant multiple and integral of cos", "Substitute back"],
         sin(x**2) / 2),
        ("x e^x", ["Integration by parts", "Exponential rule", "Exponential rule", "Combine"],
         (x - 1) * exp(x)),
        ("x sin(x)", ["Integration by parts", "Integral of sin", "Constant multiple and integral of cos",
                      "Combine"], sin(x) - x * cos(x)),
        ("ln(x)", ["Integration by parts", "Constant rule", "Constant rule", "Combine"],
         x * log(x) - x),
        ("1/(x^2 - 1)", ["Partial fractions", "Constant multiple rule", "Sum and difference rule",
                         "Reciprocal rule", "Constant multiple and reciprocal rule", "Combine",
                         "Combine"], (log(x - 1) - log(x + 1)) / 2),
        ("sin(x)^2", ["Rewrite using an identity", "Sum and difference rule", "Constant rule",
                      "Constant multiple rule", "Substitution", "Constant multiple and integral of cos",
                      "Substitute back", "Combine", "Combine"], x / 2 - sin(2 * x) / 4),
    ],
)
def test_indefinite_integral_steps(expression, expected_rules, expected):
    result = run(expression, "integrate")
    assert rules(result) == expected_rules + ["Add the constant of integration"]
    assert sp.simplify(sp.diff(result.answer, x) - sp.diff(expected, x)) == 0


def test_definite_integral_ends_with_evaluation():
    result = run("sin(x)", "integrate", lower="0", upper="pi")
    assert rules(result) == ["Integral of sin", "Evaluate F(b) − F(a)"]
    evaluation = result.steps[-1]
    assert r"\left[" in evaluation.before and evaluation.after.endswith("= 2")
    assert result.answer == 2


def test_improper_integral_evaluates_limits():
    result = run("1/x^2", "integrate", lower="1", upper="oo")
    assert rules(result)[-1] == "Evaluate the limits"
    assert result.answer == 1


def test_integral_across_a_singularity_skips_evaluation():
    result = run("1/x^2", "integrate", lower="-1", upper="1")
    assert "Evaluate F(b) − F(a)" not in rules(result)
    assert result.answer == sp.oo


def test_no_step_method_still_gives_the_answer():
    result = run("x^x", "integrate", lower="0", upper="1")  # no closed form
    assert NO_STEPS in notes(result)
    assert result.approximation == "0.783431"


def test_integral_steps_are_complete():
    for step in run("x e^x", "integrate").steps:
        assert step.rule and step.before and step.after and step.why


def test_substitution_names_u():
    step = run("x cos(x^2)", "integrate").steps[0]
    assert r"u = x^{2}" in step.after and "_u" not in step.after
