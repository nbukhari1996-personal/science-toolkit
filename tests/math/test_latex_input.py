"""MathLive LaTeX -> the engine's plain-text syntax."""

import re

import pytest
import sympy as sp
from sympy import Abs, E, Rational, Symbol, cos, exp, log, oo, pi, sin, sqrt

from tools.base import ToolInputError
from tools.math.latex import interpret
from tools.math.math_engine import parse

x, y, n = Symbol("x"), Symbol("y"), Symbol("n")
RED_BOX = r"\textcolor{#dc3545}{\boxed{"


def expr(latex):
    result = interpret(latex)
    assert result.kind == "expression"
    return parse(result.body)


@pytest.mark.parametrize(
    "latex, expected",
    [
        (r"x^{2}-5x+6", x**2 - 5 * x + 6),
        (r"x^2", x**2),
        (r"\frac{x^{2}+1}{x-1}", (x**2 + 1) / (x - 1)),
        (r"\sqrt{x}", sqrt(x)),
        (r"\sqrt[3]{x}", x ** Rational(1, 3)),
        (r"\sin\left(x\right)", sin(x)),
        (r"\sin x", sin(x)),
        (r"\sin x^{2}", sin(x**2)),  # the usual reading of sin x²
        (r"\sin^{2}x+\cos^{2}x", sin(x) ** 2 + cos(x) ** 2),
        (r"\sin 2x", sin(2 * x)),
        (r"2x", 2 * x),
        (r"xy", x * y),  # adjacent letters multiply, as in written maths
        (r"x\cdot y", x * y),
        (r"x\times y", x * y),
        (r"6\div 3", 2),
        (r"2\left(x+1\right)", 2 * x + 2),
        (r"x\left(x+1\right)", x * (x + 1)),
        (r"\left|x-3\right|", Abs(x - 3)),
        (r"|x|", Abs(x)),
        (r"e^{x}", exp(x)),
        (r"\exponentialE^{x}", exp(x)),
        (r"\mathrm{e}^{x}", exp(x)),
        (r"\pi x", pi * x),
        (r"\ln x", log(x)),
        (r"\log_{2}x", log(x) / log(2)),
        (r"\arcsin x", sp.asin(x)),
        (r"\operatorname{abs}(x)", Abs(x)),
        (r"\theta^{2}", Symbol("theta") ** 2),
        (r"\lambda x", Symbol("lamda") * x),  # SymPy's spelling; prints as λ
        (r"x\,+\,1", x + 1),
        (r"-x^{2}", -(x**2)),
        (r"x^{-1}", 1 / x),
        (r"2.5x", 2.5 * x),
        # plain text keeps working (tests, API, no-JS fallback)
        ("sin(x)*x^2", sin(x) * x**2),
        ("e^(2x)", exp(2 * x)),
        ("x^10 - 1", x**10 - 1),
        ("abs(x - 3)", Abs(x - 3)),
    ],
)
def test_expressions(latex, expected):
    assert sp.simplify(expr(latex) - expected) == 0


def test_equation_keeps_equals_sign():
    result = interpret(r"x^{2}-4=0")
    assert result.kind == "expression" and result.body.count("=") == 1


@pytest.mark.parametrize(
    "latex, lower, upper, var, body",
    [
        (r"\int_{0}^{\pi}\sin x\,\mathrm{d}x", "0", "pi", "x", sin(x)),
        (r"\int_0^\pi \sin(x)\,dx", "0", "pi", "x", sin(x)),
        (r"\int_{-\infty}^{\infty}e^{-x^{2}}\,\mathrm{d}x", "-oo", "oo", "x", exp(-(x**2))),
        (r"\int x^{2}\,\mathrm{d}x", "", "", "x", x**2),
        (r"\int_{0}^{1}t^{2}\,\differentialD t", "0", "1", "t", Symbol("t") ** 2),
        (r"\int\sin x\,dx", "", "", "x", sin(x)),  # the dx isn't part of sin's argument
    ],
)
def test_integrals(latex, lower, upper, var, body):
    result = interpret(latex)
    assert result.kind == "integral"
    assert (result.var, parse(result.lower) if lower else "", parse(result.upper) if upper else "") \
        == (var, parse(lower) if lower else "", parse(upper) if upper else "")
    assert sp.simplify(parse(result.body) - body) == 0


def test_limit():
    result = interpret(r"\lim_{x\to0}\frac{\sin x}{x}")
    assert (result.kind, result.var, parse(result.point)) == ("limit", "x", 0)
    assert parse(result.body) == sin(x) / x


def test_limit_at_infinity():
    result = interpret(r"\lim_{x\to\infty}\left(1+\frac{1}{x}\right)^{x}")
    assert parse(result.point) == oo


def test_sum():
    result = interpret(r"\sum_{n=1}^{\infty}\frac{1}{n^{2}}")
    assert (result.kind, result.var, parse(result.lower), parse(result.upper)) == ("sum", "n", 1, oo)
    assert parse(result.body) == 1 / n**2


@pytest.mark.parametrize(
    "latex, message, marked",
    [
        (r"x^{2}++3", "Two operators in a row", "+"),
        (r"x^{2}+", "missing after '+'", None),
        (r"=x", "missing before '='", "="),
        (r"\frac{1}{\placeholder{}}", "Fill in the empty box", r"\;?\;"),
        (r"\frac{1}{}", "Fill in the empty box", r"\;?\;"),
        (r"\left(\right)+1", "Fill in the empty box", r"\;?\;"),
        (r"x_{1}", "Subscripts", r"\_"),
        (r"x\gamma!", "isn't supported", "!"),
        (r"\foo x", "isn't supported", r"\foo"),
        (r"2\int x\,dx", "must be the whole expression", r"\int"),
        (r"\int x^{2}", "Add the differential", None),
        (r"\int_{0} x\,dx", "both bounds", None),
        (r"x+y,x-y", "one equation or expression", ","),
        (r"(x+1", "Missing closing ')'", "("),
        (r"x+1)", "Unmatched ')'", ")"),
        (r"\lim x", "lim with", None),
    ],
)
def test_errors_point_to_the_problem(latex, message, marked):
    with pytest.raises(ToolInputError, match=re.escape(message)) as error:
        interpret(latex)
    highlight = error.value.highlight
    assert highlight is not None and RED_BOX in highlight
    if marked is not None:
        assert RED_BOX + marked + "}}" in highlight


def test_highlight_keeps_the_rest_of_the_input():
    with pytest.raises(ToolInputError) as error:
        interpret(r"x^{2}++3")
    assert error.value.highlight == r"x^{2}+" + RED_BOX + "+}}3"


def test_empty_input():
    with pytest.raises(ToolInputError, match="Enter an expression"):
        interpret("  ")


def test_euler_e_and_constants_kept():
    assert expr(r"e") == E
    assert expr(r"\infty") == oo


def test_other_empty_boxes_render_as_squares_in_the_highlight():
    with pytest.raises(ToolInputError) as error:
        interpret(r"\frac{\placeholder{}}{\placeholder{}}")
    highlight = error.value.highlight
    assert highlight.count(RED_BOX) == 1 and r"\square" in highlight
    assert r"\placeholder" not in highlight


def test_chained_powers_group_from_the_right():
    assert expr("2^3^2") == 2**9  # 2^(3^2), not (2^3)^2
    assert expr(r"2^{3^{2}}") == 2**9


@pytest.mark.parametrize(
    "text, message, marked",
    [
        ("erf(x)", "Unknown function 'erf'", "erf"),
        ("gamma(x)", "Greek letter", "gamma"),
        (r"x\,erf(x)", "Unknown function 'erf'", "erf"),
    ],
)
def test_unknown_function_calls_are_not_read_as_products(text, message, marked):
    with pytest.raises(ToolInputError, match=re.escape(message)) as error:
        interpret(text)
    assert RED_BOX + marked + "}}" in error.value.highlight


def test_letters_before_brackets_still_multiply_when_single():
    assert expr("x(x+1)") == x * (x + 1)
    assert expr(r"xy\left(x+1\right)") == x * y * (x + 1)
