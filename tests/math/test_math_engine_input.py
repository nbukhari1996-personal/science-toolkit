"""Math engine with editor (LaTeX) input: variable inference, Evaluate, sums and the preview."""

import pytest
import sympy as sp
from sympy import FiniteSet, Symbol, oo, pi, sqrt

from tools.base import Preview, ToolInputError
from tools.math.math_engine import MathEngine, parse

x, t, a = Symbol("x"), Symbol("t"), Symbol("a")
engine = MathEngine()


def run(latex, operation):
    return engine.compute(expression=latex, operation=operation)


def test_latex_equation():
    assert run(r"x^{2}-5x+6=0", "solve").answer == FiniteSet(2, 3)


@pytest.mark.parametrize(
    "latex, expected",
    [
        (r"t^{3}", 3 * t**2),  # the only variable
        (r"ax^{2}", 2 * a * x),  # x is preferred over other letters
        (r"\theta^{2}", 2 * Symbol("theta")),  # Greek letters are variables
        (r"5", 0),
    ],
)
def test_variable_is_inferred(latex, expected):
    assert run(latex, "differentiate").answer == expected


# --- Evaluate ---

@pytest.mark.parametrize("operation", ["evaluate", "integrate"])
def test_definite_integral_template(operation):
    assert run(r"\int_{0}^{\pi}\sin x\,\mathrm{d}x", operation).answer == 2


def test_limit_template():
    assert run(r"\lim_{x\to0}\frac{\sin x}{x}", "evaluate").answer == 1


@pytest.mark.parametrize(
    "latex, expected, approx",
    [
        (r"\sum_{n=1}^{\infty}\frac{1}{n^{2}}", pi**2 / 6, "1.64493"),  # Basel problem
        (r"\sum_{n=1}^{10}n", 55, None),
        (r"\sum_{n=0}^{\infty}\frac{1}{2^{n}}", 2, None),  # geometric series
        (r"\sum_{k=1}^{n}k", None, None),  # symbolic upper limit: n(n+1)/2
    ],
)
def test_sums(latex, expected, approx):
    result = run(latex, "evaluate")
    if expected is None:
        n = Symbol("n")
        assert sp.simplify(result.answer - n * (n + 1) / 2) == 0
    else:
        assert result.answer == expected
    assert result.approximation == approx


def test_divergent_sum():
    result = run(r"\sum_{n=1}^{\infty}\frac{1}{n}", "evaluate")
    assert result.answer == oo
    assert "diverges" in " ".join(result.steps)


def test_sum_needs_integer_start():
    with pytest.raises(ToolInputError, match="whole number"):
        run(r"\sum_{n=\frac{1}{2}}^{3}n", "evaluate")


def test_evaluate_number():
    result = run(r"2^{10}+\sqrt{8}", "evaluate")
    assert result.answer == 1024 + 2 * sqrt(2)
    assert result.approximation == "1026.83"


@pytest.mark.parametrize(
    "latex, operation, message",
    [
        (r"x^{2}+1", "evaluate", "contains x"),
        (r"\int_{0}^{1}x\,dx", "differentiate", "press Evaluate"),
        (r"\lim_{x\to0}x", "solve", "press Evaluate"),
        (r"\int_{0}^{1}x=1\,dx", "evaluate", "'='"),
        (r"(10^{1000})^{1000}", "evaluate", "too large"),
    ],
)
def test_evaluate_errors(latex, operation, message):
    with pytest.raises(ToolInputError, match=message):
        run(latex, operation)


# --- preview ---

@pytest.mark.parametrize(
    "latex, shown, note, suggested",
    [
        (r"\sin x^{2}", r"\sin{\left(x^{2} \right)}", r"variable \(x\)", "simplify"),
        (r"x^{2}-4=0", r"x^{2} - 4 = 0", r"variable \(x\)", "solve"),
        (r"2^{10}+1", r"1 + 2^{10}", "", "evaluate"),
        (r"\int_{0}^{\pi}\sin x\,\mathrm{d}x", r"\int\limits_{0}^{\pi} \sin{\left(x \right)}\, dx",
         "", "evaluate"),
        (r"\lim_{x\to0}\frac{\sin x}{x}", r"\lim_{x \to 0}", "", "evaluate"),
        (r"\sum_{n=1}^{\infty}\frac{1}{n^{2}}", r"\sum_{n=1}^{\infty}", "", "evaluate"),
    ],
)
def test_preview(latex, shown, note, suggested):
    preview = engine.preview(expression=latex)
    assert isinstance(preview, Preview)
    assert shown in preview.latex
    assert (preview.note, preview.suggested) == (note, suggested)


def test_preview_keeps_structure_as_typed():
    # not expanded or simplified: the preview shows how the input was read
    assert engine.preview(expression=r"2\left(x+1\right)").latex == r"2 \left(x + 1\right)"


def test_preview_of_empty_input():
    assert engine.preview(expression="  ") is None


def test_preview_errors_point_to_the_problem():
    with pytest.raises(ToolInputError) as error:
        engine.preview(expression=r"x++1")
    assert r"\boxed{+}" in error.value.highlight


def test_greek_names_parse():
    assert parse("theta + lamda") == Symbol("theta") + Symbol("lamda")


def test_preview_of_unfinished_template_is_a_hint_not_an_error():
    preview = engine.preview(expression=r"\int_{\placeholder{}}^{\placeholder{}}\placeholder{}\,\mathrm{d}x")
    assert r"\square" in preview.latex and r"\placeholder" not in preview.latex
    assert preview.note == "fill in the empty boxes" and preview.suggested is None


def test_preview_shows_e_as_katex_can_render_it():
    preview = engine.preview(expression=r"\exponentialE^{\placeholder{}}")
    assert r"\exponentialE" not in preview.latex and r"\mathrm{e}" in preview.latex


def test_power_tower_through_compute_is_rejected():
    with pytest.raises(ToolInputError, match="too large"):
        run("9^9^9", "evaluate")
