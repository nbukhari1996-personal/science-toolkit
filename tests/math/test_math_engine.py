"""Reference values are standard textbook results (derivative/integral tables, the quadratic
formula, the Gaussian integral, Sophomore's dream)."""

import json

import pytest
from sympy import E, FiniteSet, Symbol, cos, exp, log, oo, pi, simplify, sin, sqrt

from tools.base import ToolInputError
from tools.math.math_engine import MathEngine, parse

x = Symbol("x")


def run(expression, operation, variable="x", **extra):
    return MathEngine().compute(
        expression=expression, operation=operation, variable=variable, **extra
    )


def assert_equal(actual, expected):
    assert simplify(actual - expected) == 0, f"{actual} != {expected}"


# --- parsing ---

@pytest.mark.parametrize(
    "text, expected",
    [
        ("x^2", x**2),
        ("2x", 2 * x),
        ("3x^2 + 2x", 3 * x**2 + 2 * x),
        ("2(x+1)", 2 * (x + 1)),
        ("sin(x)*x^2", sin(x) * x**2),
        ("e^x", exp(x)),
        ("ln(x)", log(x)),
        ("sqrt(x)", sqrt(x)),
        ("pi*x", pi * x),
        ("1.5x", 1.5 * x),
    ],
)
def test_parse(text, expected):
    assert parse(text) == expected


@pytest.mark.parametrize(
    "text, message",
    [
        ("", "Enter an expression"),
        ("x +* 2", "Couldn't understand"),
        ("(x + 1", "Couldn't understand"),
        ("__import__('os')", "Not allowed"),
        ("x.__class__", "Not allowed"),
        ("[x]", "Not allowed"),
        ("sinn(x)", "Unknown name 'sinn'"),
        ("xy", "Unknown name 'xy'"),
        ("9^9^9", "too large"),
        ("x" * 1001, "too long"),
    ],
)
def test_parse_rejects(text, message):
    with pytest.raises(ToolInputError, match=message):
        parse(text)


# --- differentiate ---

@pytest.mark.parametrize(
    "expression, expected",
    [
        ("x^3", 3 * x**2),
        ("4x^2 - 3x + 7", 8 * x - 3),
        ("sin(x)", cos(x)),
        ("cos(x)", -sin(x)),
        ("e^(2x)", 2 * exp(2 * x)),
        ("ln(x)", 1 / x),
        ("sin(x)*x^2", x**2 * cos(x) + 2 * x * sin(x)),
    ],
)
def test_differentiate(expression, expected):
    assert_equal(run(expression, "differentiate").answer, expected)


def test_differentiate_steps_name_the_rules():
    steps = " ".join(map(str, run("sin(x)*x^2", "differentiate").steps))
    assert "Product rule" in steps and "Power rule" in steps
    steps = " ".join(map(str, run("e^(2x)", "differentiate").steps))
    assert "Chain rule" in steps


# --- integrate ---

@pytest.mark.parametrize(
    "expression, expected",
    [
        ("x^2", x**3 / 3),
        ("3x^2 + 2x + 1", x**3 + x**2 + x),
        ("cos(x)", sin(x)),
        ("sin(x)", -cos(x)),
        ("e^x", exp(x)),
        ("1/x", log(x)),
    ],
)
def test_indefinite_integral(expression, expected):
    result = run(expression, "integrate")
    assert_equal(result.answer, expected)
    assert result.answer_latex.endswith("+ C")


@pytest.mark.parametrize(
    "expression, lower, upper, expected, approx",
    [
        ("sin(x)", "0", "pi", 2, None),
        ("x^2", "0", "3", 9, None),
        ("1/x^2", "1", "oo", 1, None),
        ("e^(-x^2)", "-oo", "oo", sqrt(pi), "1.77245"),  # Gaussian integral
    ],
)
def test_definite_integral(expression, lower, upper, expected, approx):
    result = run(expression, "integrate", lower=lower, upper=upper)
    assert_equal(result.answer, expected)
    assert result.approximation == approx


def test_definite_integral_without_closed_form_is_numeric():
    # Sophomore's dream: integral of x^x over [0, 1] = 0.78343051071213...
    result = run("x^x", "integrate", lower="0", upper="1")
    assert result.approximation == "0.783431"


def test_definite_integral_shows_fundamental_theorem_step():
    steps = " ".join(map(str, run("sin(x)", "integrate", lower="0", upper="pi").steps))
    assert "Evaluate F(b) − F(a)" in steps


def test_integral_across_a_singularity_is_not_computed_as_F_b_minus_F_a():
    # F(1) - F(-1) for F = -1/x would wrongly give -2; the integral diverges.
    result = run("1/x^2", "integrate", lower="-1", upper="1")
    assert result.answer == oo
    assert "Evaluate F(b) − F(a)" not in " ".join(map(str, result.steps))


def test_integral_needs_both_bounds():
    with pytest.raises(ToolInputError, match="both bounds"):
        run("x", "integrate", lower="0", upper="")


# --- solve ---

def test_quadratic_roots_with_steps():
    result = run("x^2 - 4 = 0", "solve")
    assert result.answer == FiniteSet(-2, 2)
    steps = " ".join(result.steps)
    assert "quadratic formula" in steps.lower() and "\\Delta = 16" in steps


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("x^2 - 5x + 6", FiniteSet(2, 3)),  # "= 0" implied
        ("2x + 3 = 7", FiniteSet(2)),
        ("x^2 = 2", FiniteSet(-sqrt(2), sqrt(2))),
        ("x^3 - x = 0", FiniteSet(-1, 0, 1)),
    ],
)
def test_solve(expression, expected):
    assert run(expression, "solve").answer == expected


def test_irrational_roots_have_approximations():
    assert run("x^2 = 2", "solve").approximation == "-1.41421, 1.41421"


def test_trig_equation_gives_all_solutions():
    result = run("sin(x) = 0", "solve")
    assert not isinstance(result.answer, FiniteSet)  # infinitely many: x = n*pi
    assert result.answer.contains(5 * pi)


@pytest.mark.parametrize(
    "expression, message",
    [
        ("x^2 + 1 = 0", "No real solutions"),
        ("x = x + 1", "No real solutions"),
    ],
)
def test_solve_without_solution(expression, message):
    with pytest.raises(ToolInputError, match=message):
        run(expression, "solve")


# --- limit ---

@pytest.mark.parametrize(
    "expression, point, expected",
    [
        ("sin(x)/x", "0", 1),
        ("(1 + 1/x)^x", "oo", E),
        ("(x^2 - 1)/(x - 1)", "1", 2),
        ("1/x^2", "0", oo),
    ],
)
def test_limit(expression, point, expected):
    assert run(expression, "limit", point=point).answer == expected


def test_limit_that_does_not_exist():
    with pytest.raises(ToolInputError, match="from the left it is -∞, from the right ∞"):
        run("1/x", "limit", point="0")


def test_complex_roots_named_when_no_real_ones():
    with pytest.raises(ToolInputError, match=r"Complex solutions: (i, -i|-i, i)\."):
        run("x^2 + 1 = 0", "solve")


def test_solutions_listed_in_increasing_order():
    assert run("x^2 = 2", "solve").answer_latex == r"x = - \sqrt{2},\quad x = \sqrt{2}"


def test_limit_indeterminate_form_step():
    steps = " ".join(run("sin(x)/x", "limit", point="0").steps)
    assert "indeterminate" in steps


# --- simplify / expand / factor ---

def test_simplify():
    assert run("sin(x)^2 + cos(x)^2", "simplify").answer == 1


def test_expand():
    assert run("(x + 1)^2", "expand").answer == x**2 + 2 * x + 1


def test_factor():
    assert run("x^2 - 4", "factor").answer == (x - 2) * (x + 2)


# --- input validation ---

@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"expression": "x^2 = 1", "operation": "differentiate"}, "only allowed when solving"),
        ({"expression": "x = 1 = 2", "operation": "solve"}, "one '='"),
        ({"expression": "x", "operation": "differentiate", "variable": "xy"}, "single letter"),
        ({"expression": "x", "operation": "differentiate", "variable": "e"}, "Euler"),
        ({"expression": "x", "operation": "transmogrify"}, "Unsupported operation"),
        ({"expression": "x", "operation": "limit", "point": "y"}, "must be a number"),
        ({"expression": "x^x", "operation": "integrate"}, "No closed-form antiderivative"),
    ],
)
def test_rejects_invalid_input(kwargs, message):
    kwargs.setdefault("variable", "x")
    with pytest.raises(ToolInputError, match=message):
        MathEngine().compute(**kwargs)


# --- plots ---

def test_plot_of_function_and_derivative():
    plot = run("sin(x)*x^2", "differentiate").plot
    assert [trace["name"] for trace in plot["data"]] == ["f(x)", "f′(x)"]
    json.dumps(plot, allow_nan=False)  # NaN would break JSON.parse in the browser


def test_plot_shades_definite_integral():
    plot = run("sin(x)", "integrate", lower="0", upper="pi").plot
    area = [t for t in plot["data"] if t.get("fill") == "tozeroy"]
    assert len(area) == 1
    assert min(area[0]["x"]) == 0 and max(area[0]["x"]) == pytest.approx(3.14159265)


def test_plot_marks_roots():
    plot = run("x^2 - 4", "solve").plot
    roots = [t for t in plot["data"] if t["mode"] == "markers"][0]
    assert roots["x"] == [-2.0, 2.0]


def test_plot_handles_undefined_regions():
    plot = run("ln(x)", "differentiate").plot  # undefined for x <= 0
    ys = plot["data"][0]["y"]
    assert None in ys and any(isinstance(y, float) for y in ys)
    json.dumps(plot, allow_nan=False)


def test_no_plot_for_multiple_variables():
    assert run("a*x^2", "differentiate").plot is None
