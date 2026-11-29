"""Size limits, output shortening, and the solve / factor fallbacks."""

import pytest
import sympy as sp
from sympy import FiniteSet, LambertW, Symbol, exp

from tools.base import ToolInputError
from tools.math.math_engine import MAX_LATEX, MathEngine, display, expanded_terms, parse

x, y = Symbol("x"), Symbol("y")


def run(expression, operation, **extra):
    return MathEngine().compute(expression=expression, operation=operation, variable="x", **extra)


def numbers(text):
    return [float(part) for part in text.split(", ")]


# --- exponent limit (1,000) ---

def test_exponent_limit():
    assert parse("x^1000") == x**1000
    with pytest.raises(ToolInputError, match="limit 1000"):
        parse("(x + 1)^1001")


# --- term count before expanding (2,000) ---

@pytest.mark.parametrize(
    "text, terms",
    [
        ("(x + 1)^10", 11),
        ("(a + b + c + d)^15", 816),  # C(18, 3)
        ("(x + y + z + 1)^30", 5456),  # C(33, 3)
        ("(x + 1)^100 (x - 1)^100", 201),  # one variable: at most degree + 1 terms
        ("(x + 1)^3 + (y + 1)^2", 7),
        ("sin(x)", 1),
    ],
)
def test_expanded_terms_upper_bound(text, terms):
    assert expanded_terms(parse(text)) == terms


@pytest.mark.parametrize(
    "expression, operation",
    [
        ("(x + y + z + 1)^30", "expand"),
        ("(a + b + c + d + f + g)^20", "expand"),
        ("(x + y + z + 1)^30 - 1", "factor"),
    ],
)
def test_too_many_terms_is_rejected(expression, operation):
    with pytest.raises(ToolInputError, match=r"about \d+ terms \(limit 2000\)"):
        run(expression, operation)


def test_many_terms_within_limit_still_expand():
    assert run("(a + b + c + d)^15", "expand").answer.is_Add


# --- output size cap ---

def test_long_result_is_shortened_but_kept_exact():
    result = run("(x + 1)^1000", "expand")
    assert sp.Poly(result.answer, x).degree() == 1000  # full answer kept
    assert len(result.answer_latex) <= MAX_LATEX
    assert result.answer_latex.startswith("x^{1000} + 1000 x^{999}")
    assert r"\cdots" in result.answer_latex and result.answer_latex.endswith("+ 1")
    assert "1,001 terms" in " ".join(result.steps)
    assert all(len(step) <= MAX_LATEX for step in result.steps)


def test_display_of_long_non_sum():
    text = display(sp.Mul(*[sp.Symbol(f"y{i}") for i in range(200)]), limit=100)
    assert text == r"\text{(too long to display: 1,489 characters)}"


# --- solve: degree > 20 uses numeric roots ---

def test_degree_20_is_still_exact():
    assert run("x^20 - 1", "solve").answer == FiniteSet(-1, 1)


def test_high_degree_uses_numeric_roots():
    result = run("x^30 - x - 1", "solve")
    roots = [float(r) for r in result.answer]
    assert roots == pytest.approx([-0.919461350011068, 1.02377712786146], abs=1e-12)
    assert all(abs(r**30 - r - 1) < 1e-9 for r in roots)
    assert r"\approx" in result.answer_latex and "numeric" in result.answer_latex
    assert "nroots" in " ".join(result.steps)


def test_high_degree_without_real_roots():
    with pytest.raises(ToolInputError, match="No real solutions"):
        run("x^22 + 1", "solve")


# --- solve: real solution set SymPy can't simplify ---

def test_unsimplified_empty_real_set_says_no_real_solutions():
    with pytest.raises(ToolInputError, match=r"No real solutions\. Complex solutions: ≈"):
        run("x^4 + x + 1", "solve")


def test_unsimplified_real_set_keeps_real_roots():
    result = run("x^3 - 3x + 1", "solve")  # three real roots, written by SymPy with i
    assert numbers(result.approximation) == pytest.approx([-1.87939, 0.347296, 1.53209])


def test_symbolic_candidates_are_left_to_sympy():
    # Reals ∩ {±sqrt(1 - y^2)}: whether these are real depends on y, so it can't be decided
    result = run("x^2 + y^2 = 1", "solve")
    assert isinstance(result.answer, sp.Intersection)


# --- solve: fallbacks when solveset fails ---

def test_lambert_w_via_solve():
    result = run("x e^x = 1", "solve")
    assert result.answer == FiniteSet(LambertW(1))
    assert result.approximation == "0.567143"
    assert "may not list every solution" in " ".join(result.steps)


def test_lambert_w_log():
    result = run("ln(x) + x = 2", "solve")
    assert result.answer == FiniteSet(LambertW(exp(2)))
    assert result.approximation == "1.55715"


def test_solve_fallback_with_several_roots():
    assert numbers(run("2^x = x^2", "solve").approximation) == pytest.approx([-0.766665, 2, 4])


def test_solve_fallback_drops_complex_values():
    result = run("sin(cos(x)) = 1/2", "solve")  # solve() also returns acos(5*pi/6), complex
    assert numbers(result.approximation) == pytest.approx([1.01973, 5.26346], abs=1e-5)


def test_numeric_fallback_is_labelled():
    result = run("tan(x) = x", "solve")
    roots = sorted(float(r) for r in result.answer)
    assert roots == pytest.approx([-7.72525, -4.49341, 0, 4.49341, 7.72525], abs=1e-5)
    assert "numeric" in result.answer_latex and r"\approx" in result.answer_latex
    assert "[-10, 10]" in " ".join(result.steps)  # says where it searched


def test_numeric_fallback_without_roots():
    with pytest.raises(ToolInputError, match="no real roots were found numerically"):
        run("x^2 + cos(e^x) + 2 = 0", "solve")  # always >= 1


# --- factor: integers ---

@pytest.mark.parametrize(
    "expression, factors, latex",
    [
        ("600", {2: 3, 3: 1, 5: 2}, r"2^{3} \cdot 3 \cdot 5^{2}"),
        ("-12", {-1: 1, 2: 2, 3: 1}, r"-1 \cdot 2^{2} \cdot 3"),
        ("97", {97: 1}, "97"),
        ("2^64 + 1", {274177: 1, 67280421310721: 1}, r"274177 \cdot 67280421310721"),
    ],
)
def test_factor_integer(expression, factors, latex):
    result = run(expression, "factor")
    assert result.answer == factors
    assert result.answer_latex == latex


def test_prime_is_reported():
    assert "97 is prime" in " ".join(run("97", "factor").steps)


@pytest.mark.parametrize(
    "expression, message",
    [
        ("10^25 + 1", "limit 20 digits"),
        ("1", "no prime factorization"),
        ("0", "no prime factorization"),
    ],
)
def test_factor_integer_rejects(expression, message):
    with pytest.raises(ToolInputError, match=message):
        run(expression, "factor")
