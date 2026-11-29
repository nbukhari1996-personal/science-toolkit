"""Math engine: solve, simplify, expand, factor, differentiate, integrate and take limits."""

import math
import re
import string

import numpy as np
import sympy as sp
from mpmath.libmp.libhyper import NoConvergence
from sympy.integrals.risch import NonElementaryIntegral
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_application,
    implicit_multiplication,
    parse_expr,
    standard_transformations,
)

from tools import router
from tools.base import Input, Preview, Result, Step, Tool, ToolInputError
from tools.math import steps as step_engine
from tools.math.latex import GREEK_NAMES, MAX_LATEX, PLAIN_CONSTANTS, PLAIN_FUNCTIONS, _latex, display, displayable, interpret
from tools.registry import register

MAX_LENGTH = 1_000
MAX_DIGITS = 10_000  # digits of an exact number built from powers, e.g. (10^1000)^1000
# Limits from benchmarks/bench_math_engine.py: beyond these, answers take seconds to minutes
# and are too large to read or render anyway.
MAX_EXPONENT = 1_000  # larger exact powers (e.g. 9^9^9) would take forever to compute
MAX_TERMS = 2_000  # terms an expansion may produce (checked before expanding)
MAX_EXACT_DEGREE = 20  # polynomials of higher degree are solved numerically (nroots)
MAX_FACTOR_DIGITS = 20  # larger integers can take far too long to factor
NUMERIC_RANGE = (-10, 10)  # where the numeric fallback looks for roots

FUNCTIONS = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "cot": sp.cot, "sec": sp.sec, "csc": sp.csc,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan,
    "arcsin": sp.asin, "arccos": sp.acos, "arctan": sp.atan,
    "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "exp": sp.exp, "ln": sp.log, "log": sp.log, "sqrt": sp.sqrt, "abs": sp.Abs,
}
CONSTANTS = {"pi": sp.pi, "e": sp.E, "E": sp.E, "oo": sp.oo, "inf": sp.oo}

# parse_expr turns the text into Python code and eval()s it. That's only safe because
# _check_tokens lets through nothing but numbers, operators and the names below, and
# the code runs with no builtins: there is no way to reach attributes or other objects.
_GLOBALS = {
    "__builtins__": {},
    **{cls.__name__: cls for cls in (sp.Symbol, sp.Integer, sp.Float, sp.Rational,
                                     sp.Add, sp.Mul, sp.Pow)},
    **FUNCTIONS,
}
_LOCALS = {**{c: sp.Symbol(c) for c in string.ascii_letters},
           **{name: sp.Symbol(name) for name in GREEK_NAMES}, **CONSTANTS}
_TRANSFORMS = standard_transformations + (
    implicit_multiplication, implicit_application, convert_xor,
)
_TOKEN = re.compile(r"\s+|\d+\.?\d*|\.\d+|[A-Za-z]+|[-+*/^(),=]")

OPERATIONS = {
    "evaluate": "Evaluate",
    "solve": "Solve",
    "simplify": "Simplify",
    "expand": "Expand",
    "factor": "Factor",
    "differentiate": "Differentiate",
    "integrate": "Integrate",
    "limit": "Limit",
}

BLUE, DARK, AREA = "#0d6efd", "#212529", "rgba(13, 110, 253, 0.2)"


# --- parsing ---

def _check_tokens(text):
    pos = 0
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if not match:
            raise ToolInputError(
                f"Not allowed: {text[pos]!r}. Use numbers, letters, + - * / ^ ( ) and =."
            )
        token = match.group()
        if token.isalpha() and len(token) > 1 and token not in FUNCTIONS.keys() | CONSTANTS.keys() | GREEK_NAMES:
            raise ToolInputError(
                f"Unknown name {token!r}. Known functions: {', '.join(sorted(FUNCTIONS))}. "
                "Variables are single letters; write products as x*y or x y."
            )
        pos = match.end()


def _check_exponents(expr):
    for node in sp.preorder_traversal(expr):
        if not (node.is_Pow and node.exp.is_number):
            continue
        exponent = abs(sp.N(node.exp))
        if exponent > MAX_EXPONENT:
            raise ToolInputError(f"Exponent is too large in {plain(node)} (limit {MAX_EXPONENT}).")
        if node.base.is_number:
            base = abs(sp.N(node.base))
            if base > 1 and exponent * sp.log(base, 10) > MAX_DIGITS:
                digits = int(exponent * sp.log(base, 10)) + 1
                raise ToolInputError(f"Number is too large: {plain(node)} has about {digits:,} "
                                     f"digits (limit {MAX_DIGITS:,}).")


def parse(text, evaluate=True):
    """Parse an expression (no '='): ^ means power, 2x means 2*x, e is Euler's number.
    evaluate=False keeps the structure as typed (for showing how the input was read)."""
    text = text.strip()
    if not text:
        raise ToolInputError("Enter an expression.")
    if len(text) > MAX_LENGTH:
        raise ToolInputError(f"Expression is too long (limit {MAX_LENGTH} characters).")
    _check_tokens(text)
    try:
        options = {"local_dict": dict(_LOCALS), "global_dict": dict(_GLOBALS),
                   "transformations": _TRANSFORMS}
        _check_exponents(parse_expr(text, evaluate=False, **options))
        expr = parse_expr(text, evaluate=evaluate, **options)
    except ToolInputError:
        raise
    except Exception:  # SyntaxError, TokenError, TypeError, ... from malformed input
        raise ToolInputError(f"Couldn't understand {text!r}. Check the brackets and operators.")
    if expr.has(sp.nan, sp.zoo):
        raise ToolInputError(f"{text!r} is undefined (e.g. division by zero).")
    return expr


def parse_variable(text):
    text = text.strip()
    if text in ("e", "E"):
        raise ToolInputError("e is Euler's number; choose another letter for the variable.")
    if not (re.fullmatch(r"[A-Za-z]", text) or text in GREEK_NAMES):
        raise ToolInputError("The variable must be a single letter, e.g. x or t, or a Greek letter.")
    return sp.Symbol(text)


def infer_variable(*exprs):
    """x if used, else t, y or z, else the first symbol used (alphabetically); x if none."""
    names = sorted({str(s) for e in exprs for s in e.free_symbols})
    for preferred in ("x", "t", "y", "z"):
        if preferred in names:
            return sp.Symbol(preferred)
    return sp.Symbol(names[0]) if names else sp.Symbol("x")


def parse_number(text, name):
    value = parse(text)
    if value.free_symbols or value.is_extended_real is not True:
        raise ToolInputError(f"The {name} must be a number, e.g. 0, pi/2, oo (∞) or -oo.")
    return value


# --- formatting ---

L = display  # every result shown on the page goes through the size cap


def _paren_latex(e):
    """LaTeX of e, bracketed if it's a sum or negative (to follow a minus sign)."""
    text = L(e)
    return rf"\left({text}\right)" if isinstance(e, sp.Add) or text.startswith("-") else text


def size_note(expr):
    """A step explaining a shortened result, or None."""
    if len(_latex(expr)) <= MAX_LATEX:
        return None
    if isinstance(expr, sp.Add):
        return (f"The exact result has {len(expr.args):,} terms; only the first few and the "
                "last are shown.")
    return "The exact result is too long to show in full."


def expanded_terms(expr):
    """Upper bound on the number of terms expand(expr) produces, found without expanding."""
    bound = _term_bound(expr)
    symbols = expr.free_symbols
    if symbols and expr.is_polynomial(*symbols):
        # a polynomial of total degree d in v variables has at most C(d + v, v) terms
        bound = min(bound, math.comb(_degree(expr) + len(symbols), len(symbols)))
    return bound


def _term_bound(e):
    if e.is_Add:
        return sum(_term_bound(a) for a in e.args)
    if e.is_Mul:
        return math.prod(_term_bound(a) for a in e.args)
    if e.is_Pow and e.exp.is_Integer and e.exp > 0:
        k, n = _term_bound(e.base), int(e.exp)
        return math.comb(n + k - 1, k - 1)  # multinomial: monomials of degree n in k terms
    return 1


def _degree(e):
    """Total degree of a polynomial expression, without expanding it."""
    if e.is_Symbol:
        return 1
    if e.is_Add:
        return max(_degree(a) for a in e.args)
    if e.is_Mul:
        return sum(_degree(a) for a in e.args)
    if e.is_Pow:
        return _degree(e.base) * int(e.exp)
    return 0


def _check_terms(expr):
    terms = expanded_terms(expr)
    if terms > MAX_TERMS:
        raise ToolInputError(f"Expanding this would give about {terms} terms (limit {MAX_TERMS}).")


def plain(value):
    """Short plain-text form for messages, e.g. "-∞", "1 + 2*i"."""
    return str(value).replace("oo", "∞").replace("I", "i")


def approximate(value):
    """6-significant-figure decimal, only where it adds information."""
    if not value.is_number or value.is_Integer or value.is_Float:
        return None
    number = sp.N(value, 15)  # also evaluates integrals SymPy found no closed form for
    if not (number.is_Float and number.is_finite):  # complex, infinite or unevaluated
        return None
    return f"{float(number):.6g}"


# --- plotting ---

def _sample(expr, var, xs):
    """Values of expr at xs as a JSON-safe list: None where undefined, complex or off-scale."""
    try:
        with np.errstate(all="ignore"):
            raw = np.broadcast_to(np.asarray(sp.lambdify(var, expr, "numpy")(xs)), xs.shape)
            if np.iscomplexobj(raw):
                raw = np.where(np.abs(raw.imag) < 1e-12, raw.real, np.nan)
            ys = raw.astype(float)
    except (TypeError, ValueError, NameError, ZeroDivisionError, AttributeError,
            NotImplementedError):  # e.g. an unevaluated Derivative can't be turned into numpy code
        return None
    finite = ys[np.isfinite(ys)]
    if finite.size == 0:
        return None
    # Hide values far off the typical scale (e.g. near asymptotes) so they don't flatten the plot.
    lo, hi = np.percentile(finite, [5, 95])
    span = (hi - lo) or 1.0
    keep = np.isfinite(ys) & (ys > lo - 10 * span) & (ys < hi + 10 * span)
    return [float(y) if k else None for y, k in zip(ys, keep)]


def _line(name, expr, var, xs, color, dash="solid"):
    ys = _sample(expr, var, xs)
    if ys is None:
        return None
    return {"type": "scatter", "mode": "lines", "name": name, "x": xs.tolist(), "y": ys,
            "line": {"color": color, "dash": dash}}


def _markers(name, xs, ys):
    return {"type": "scatter", "mode": "markers", "name": name, "x": xs, "y": ys,
            "marker": {"color": DARK, "size": 9}}


def build_plot(f, var, x_range=(-10.0, 10.0), lines=(), extra=()):
    """Plot f (plus any (name, expr) `lines` and extra traces) if f is a function of var alone."""
    if f.free_symbols != {var}:
        return None
    xs = np.linspace(*x_range, 600)
    v = L(var) if len(str(var)) == 1 else str(var)
    traces = [_line(f"f({v})", f, var, xs, BLUE)]
    traces += [_line(name, expr, var, xs, DARK, "dash") for name, expr in lines]
    traces = [t for t in traces if t] + list(extra)
    if not traces:
        return None
    return {
        "data": traces,
        "layout": {
            "height": 340,
            "margin": {"l": 50, "r": 20, "t": 10, "b": 40},
            "xaxis": {"title": {"text": str(var)}, "zeroline": True},
            "yaxis": {"zeroline": True},
            "legend": {"orientation": "h", "y": -0.2},
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "#ffffff",
        },
    }


def _range_around(points, pad=3.0):
    lo, hi = min(points), max(points)
    return lo - pad, hi + pad


# --- solving helpers ---

def _numeric_poly(f, var):
    """f as a Poly in var if it's a polynomial with numeric coefficients, else None."""
    if not f.is_polynomial(var):
        return None
    _check_terms(f)
    poly = sp.Poly(f, var)
    return poly if all(c.is_number for c in poly.all_coeffs()) else None


def _is_real(value):
    """Whether a number is real; decided numerically (50 digits) when SymPy can't tell."""
    if value.is_real is not None:
        return bool(value.is_real)
    re_part, im_part = sp.N(value, 50).as_real_imag()
    return abs(im_part) <= sp.Float("1e-40", 50) * max(1, abs(re_part))


def _real_candidates(solutions):
    """For Reals ∩ {a, b, ...} (SymPy couldn't decide which are real), the set {a, b, ...}."""
    if isinstance(solutions, sp.Intersection) and sp.S.Reals in solutions.args:
        finite = [a for a in solutions.args if isinstance(a, sp.FiniteSet)]
        if len(finite) == 1 and len(solutions.args) == 2 and all(c.is_number for c in finite[0]):
            return finite[0]
    return None


def complex_list(values):
    """Exact if short, e.g. "i, -i"; otherwise numeric, e.g. "≈ 0.727 + 0.934i"."""
    if all(len(plain(v)) <= 30 for v in values):
        return ", ".join(plain(v) for v in values)
    parts = []
    for value in values:
        re_part, im_part = (float(p) for p in sp.N(value, 15).as_real_imag())
        parts.append(f"≈ {re_part:.6g} {'-' if im_part < 0 else '+'} {abs(im_part):.6g}i")
    return ", ".join(parts)


def numeric_real_roots(f, var, x_range=NUMERIC_RANGE, points=4001):
    """Real roots of f in x_range: sign changes on a grid, refined by bisection. Misses roots
    where f touches zero without crossing it; rejects sign changes across poles."""
    xs = np.linspace(*x_range, points)
    try:
        with np.errstate(all="ignore"):
            ys = np.broadcast_to(np.asarray(sp.lambdify(var, f, "numpy")(xs)), xs.shape)
            if np.iscomplexobj(ys):
                ys = np.where(np.abs(ys.imag) < 1e-12, ys.real, np.nan)
            ys = ys.astype(float)
    except (TypeError, ValueError, NameError, ZeroDivisionError, AttributeError):
        return []
    roots = []
    for i in range(points - 1):
        a, b = ys[i], ys[i + 1]
        if not (np.isfinite(a) and np.isfinite(b)):
            continue
        if a == 0:
            roots.append(float(xs[i]))
        elif a * b < 0:
            try:
                root = sp.nsolve(f, var, (xs[i], xs[i + 1]), solver="bisect", verify=False)
            except (ValueError, ZeroDivisionError, NoConvergence):
                continue
            if abs(complex(f.subs(var, root).evalf())) < 1e-8:  # a root, not a pole
                roots.append(float(root))
    unique = []
    for root in sorted(roots):
        if not unique or abs(root - unique[-1]) > 1e-9:
            unique.append(root)
    return unique


# --- operations ---

@register
class MathEngine(Tool):
    slug = "math-engine"
    name = "Math engine"
    domain = "math"
    summary = "Solve, simplify, differentiate, integrate, take limits and add up series, exactly."
    inputs = (
        Input("expression", "Expression or equation", "math", wide=True,
              placeholder=r"\text{Type maths}"),
        Input("operation", "Operation", "choice", as_buttons=True,
              options=lambda values: [(k, v) for k, v in OPERATIONS.items() if k != "limit"]),
    )
    examples = (
        ("Solve", "solve", r"x^{2}-5x+6=0"),
        ("Differentiate", "differentiate", r"x^{2}\sin x"),
        ("Evaluate", "evaluate", r"\int_{0}^{\pi}\sin x\,\mathrm{d}x"),
        ("Evaluate", "evaluate", r"\lim_{x\to0}\frac{\sin x}{x}"),
        ("Evaluate", "evaluate", r"\sum_{n=1}^{\infty}\frac{1}{n^{2}}"),
        ("Factor", "factor", r"x^{4}-1"),
    )
    has_preview = True
    assumptions = (
        "Results are exact (SymPy); decimals are shown to 6 significant figures.",
        "Equations are solved over the real numbers.",
        "log and ln are the natural logarithm. Antiderivatives are valid where defined: "
        "e.g. ∫1/x dx is given as ln(x), which over all non-zero reals means ln|x|.",
        "Two-sided limits require the left- and right-hand limits to agree.",
        "The variable is x if the input uses x; otherwise t, y or z; otherwise its only letter.",
    )

    def compute(self, expression, operation, variable="", lower="", upper="", point=""):
        """expression: the editor's LaTeX, or plain text. lower/upper/point are for the
        integrate and limit operations when the input is a plain expression."""
        if operation not in OPERATIONS:
            raise ToolInputError(f"Unsupported operation: {operation!r}.")
        read = interpret(expression)
        if read.kind != "expression":
            return self._evaluate_construct(read, operation)

        if read.body.count("=") > 1:
            raise ToolInputError("Use at most one '=' in an equation.")
        if "=" in read.body:
            if operation != "solve":
                raise ToolInputError("'=' is only allowed when solving an equation.")
            left, right = (parse(side) for side in read.body.split("="))
            var = parse_variable(variable) if variable.strip() else infer_variable(left, right)
            return self.solve(left - right, var, sp.Eq(left, right, evaluate=False))
        f = parse(read.body)
        var = parse_variable(variable) if variable.strip() else infer_variable(f)
        if operation == "solve":
            return self.solve(f, var, sp.Eq(f, 0, evaluate=False))
        if operation == "evaluate":
            return self.evaluate(f)
        if operation == "integrate":
            return self.integrate(f, var, lower, upper)
        if operation == "limit":
            return self.limit(f, var, point)
        return getattr(self, operation)(f, var)

    def _evaluate_construct(self, read, operation):
        """An integral, limit or sum typed as the whole expression."""
        matching = {"integral": "integrate", "limit": "limit", "sum": None}[read.kind]
        if operation not in ("evaluate", matching):
            raise ToolInputError(f"This is {'an' if read.kind == 'integral' else 'a'} "
                                 f"{read.kind}: press Evaluate to compute it.")
        if "=" in read.body:
            raise ToolInputError("'=' is only allowed when solving an equation.")
        f, var = parse(read.body), parse_variable(read.var)
        if read.kind == "integral":
            return self.integrate(f, var, read.lower, read.upper)
        if read.kind == "limit":
            return self.limit(f, var, read.point)
        return self.sum(f, var, read.lower, read.upper)

    def preview(self, expression="", **_):
        """How the input is read: unevaluated, with the variable and a suggested operation."""
        if not expression.strip():
            return None
        if r"\placeholder" in expression:  # a template still being filled in
            return Preview(latex=displayable(expression), note="fill in the empty boxes")
        read = interpret(expression)
        if read.kind == "expression":
            sides = [parse(side, evaluate=False) for side in read.body.split("=")]
            if len(sides) > 2:
                raise ToolInputError("Use at most one '=' in an equation.")
            shown = sp.Eq(*sides, evaluate=False) if len(sides) == 2 else sides[0]
            symbols = set().union(*(side.free_symbols for side in sides))
            note = rf"variable \({L(infer_variable(*sides))}\)" if symbols else ""
            suggested = "solve" if len(sides) == 2 else "simplify" if symbols else "evaluate"
            return Preview(latex=L(shown), note=note, suggested=suggested)
        f, var = parse(read.body, evaluate=False), parse_variable(read.var)
        if read.kind == "integral" and read.lower:
            shown = sp.Integral(f, (var, parse(read.lower, False), parse(read.upper, False)))
        elif read.kind == "integral":
            shown = sp.Integral(f, var)
        elif read.kind == "limit":
            shown = sp.Limit(f, var, parse(read.point, False), dir="+-")
        else:
            shown = sp.Sum(f, (var, parse(read.lower, False), parse(read.upper, False)))
        return Preview(latex=L(shown), suggested="evaluate")

    def evaluate(self, f):
        if f.free_symbols:
            names = ", ".join(sorted(str(s) for s in f.free_symbols))
            raise ToolInputError(f"Evaluate works on numbers, integrals, limits and sums, but this "
                                 f"contains {names}. Choose another operation, such as Simplify.")
        value = sp.simplify(f)
        steps = [rf"Evaluate \({L(f)}\) exactly.", rf"Exact value: \({L(value)}\)"]
        approximation = approximate(value)
        if approximation:
            steps.append(f"Decimal value: ≈ {approximation}")
        return Result(
            answer=value,
            answer_latex=L(value),
            approximation=approximation,
            formula=rf"{L(f)} = {L(value)}",
            variables=[],
            steps=steps,
            explanation="The exact value keeps roots, π and fractions as they are; the decimal "
                        "is rounded to 6 significant figures.",
        )

    def sum(self, f, var, lower, upper):
        v = L(var)
        a, b = parse(lower), parse(upper)
        for bound, name in ((a, "start"), (b, "end")):
            if bound.is_number and not (bound.is_integer or bound.is_infinite):
                raise ToolInputError(f"The {name} of a sum must be a whole number (or ∞).")
        value = sp.summation(f, (var, a, b))
        if value.has(sp.nan, sp.zoo):
            raise ToolInputError("The sum is undefined.")
        steps = [rf"Add \({L(f)}\) for \({v} = {L(a)}, {L(a + 1)}, \ldots, {L(b)}\)."]
        if isinstance(value, sp.Sum):
            steps.append("SymPy found no closed form, so the value is computed numerically.")
        elif value.is_infinite:
            steps.append("The sum diverges: the partial sums grow without bound.")
        elif b.is_infinite:
            steps.append("The partial sums approach this value, so the infinite sum converges.")
        steps.append(rf"Result: \({L(value)}\)")
        return Result(
            answer=value,
            answer_latex=L(value),
            approximation=approximate(value),
            formula=rf"\sum_{{{v}={L(a)}}}^{{{L(b)}}} {L(f)}",
            variables=[(v, "the index, counting up by 1")],
            steps=steps,
            explanation="A sum adds up the expression for each whole-number value of the index "
                        "from the start to the end. An infinite sum has a value only if the "
                        "partial sums settle down (converge).",
        )

    # --- solve ---

    def solve(self, f, var, equation):
        v = L(var)
        steps = [rf"Solve \({L(equation)}\) for \({v}\) over the real numbers."]
        if equation.rhs != 0:
            steps.append(rf"Move everything to one side: \({L(f)} = 0\)")
        before_method = len(steps)
        formula = L(equation)
        poly = _numeric_poly(f, var)
        numeric = False

        if poly is not None and poly.degree() > MAX_EXACT_DEGREE:
            solutions, numeric = self._polynomial_nroots(poly, steps), True
        else:
            solutions = sp.solveset(f, var, sp.S.Reals)
            if isinstance(solutions, sp.ConditionSet):
                solutions, numeric = self._solve_fallback(f, var, steps)
            elif not isinstance(solutions, sp.FiniteSet) and (
                    poly is not None or _real_candidates(solutions) is not None):
                solutions = self._decide_real(solutions, poly, steps)
        if solutions == sp.S.EmptySet:
            raise ToolInputError(self._no_real_solutions(f, var, poly))

        if poly is not None and not numeric and poly.degree() == 1:
            a, b = poly.all_coeffs()
            formula = rf"a{v} + b = 0 \;\Rightarrow\; {v} = -\frac{{b}}{{a}}"
            steps.append(rf"Linear equation with \(a = {L(a)},\ b = {L(b)}\): "
                         rf"\({v} = -\frac{{{L(b)}}}{{{L(a)}}}\)")
        elif poly is not None and not numeric and poly.degree() == 2:
            a, b, c = poly.all_coeffs()
            disc = b**2 - 4 * a * c
            formula = rf"{v} = \frac{{-b \pm \sqrt{{b^2 - 4ac}}}}{{2a}}"
            steps.append(rf"Quadratic \(a{v}^2 + b{v} + c = 0\) with "
                         rf"\(a = {L(a)},\ b = {L(b)},\ c = {L(c)}\)")
            count = ("two real roots" if disc > 0 else
                     "one repeated real root" if disc == 0 else "no real roots")
            steps.append(rf"Discriminant \(b^2 - 4ac\): \(\Delta = {L(disc)}\), "
                         f"so there {'is' if disc == 0 else 'are'} {count}.")
            steps.append(rf"Apply the quadratic formula: \({formula}\)")
        if len(steps) == before_method:
            steps.append("Solved with SymPy's solveset.")

        extra, x_range, approximation = [], (-10.0, 10.0), None
        if isinstance(solutions, sp.FiniteSet):
            real_values = sorted(float(sp.N(s)) for s in solutions if s.is_real)
            if numeric:
                answer_latex = (r",\quad ".join(rf"{v} \approx {n:.6g}" for n in real_values)
                                + r"\quad \text{(numeric)}")
            else:
                ordered = sorted(solutions, key=lambda s: float(sp.N(s)) if s.is_real else 0.0)
                answer_latex = r",\quad ".join(f"{v} = {L(s)}" for s in ordered)
                if any(s.is_real and not s.is_Integer for s in solutions):
                    approximation = ", ".join(f"{n:.6g}" for n in real_values)
            if len(answer_latex) > MAX_LATEX:
                answer_latex = rf"\text{{({len(solutions)} solutions; too long to display)}}"
            if real_values:
                extra.append(_markers("solutions", real_values, [0.0] * len(real_values)))
                x_range = _range_around(real_values)
        else:
            answer_latex = rf"{v} \in {L(solutions)}"
        steps.append(rf"Solutions: \({answer_latex}\)")

        return Result(
            answer=solutions,
            answer_latex=answer_latex,
            approximation=approximation,
            formula=formula,
            variables=[(v, "the unknown")],
            steps=steps,
            explanation=f"A solution is a value of {var} that makes both sides equal. "
                        "On the plot, the solutions are where the curve crosses zero.",
            plot=build_plot(f, var, x_range, extra=extra),
        )

    def _polynomial_nroots(self, poly, steps):
        try:
            roots = poly.nroots(n=15, maxsteps=100)
        except NoConvergence:
            raise ToolInputError("Couldn't find the roots numerically (no convergence).")
        steps.append(f"The polynomial has degree {poly.degree()}, above {MAX_EXACT_DEGREE}, so "
                     "its roots are found numerically with SymPy's nroots (15 significant "
                     "digits) instead of exactly.")
        return sp.FiniteSet(*[r for r in roots if r.is_real])

    def _decide_real(self, solutions, poly, steps):
        """solveset returned Reals ∩ {candidates} without deciding which are real."""
        if poly is not None:
            steps.append("SymPy couldn't tell which roots are real, so the real roots were "
                         "isolated exactly with real_roots.")
            return sp.FiniteSet(*sp.real_roots(poly))
        steps.append("SymPy couldn't tell which candidate solutions are real, so each was "
                     "checked numerically (50 significant digits).")
        return sp.FiniteSet(*[c for c in _real_candidates(solutions) if _is_real(c)])

    def _solve_fallback(self, f, var, steps):
        """solveset failed: try solve (e.g. Lambert W), then a numeric search."""
        try:
            candidates = sp.solve(f, var)
        except (NotImplementedError, ValueError, TypeError):
            candidates = []
        real = [c for c in candidates if c.free_symbols or _is_real(c)]
        if real:
            steps.append("SymPy's solveset couldn't solve this; SymPy's solve found the "
                         "solutions below, but it may not list every solution (e.g. other "
                         "branches or periodic repeats).")
            if len(real) < len(candidates):
                steps.append(f"Dropped {len(candidates) - len(real)} complex value(s).")
            return sp.FiniteSet(*real), False
        if f.free_symbols != {var}:
            raise ToolInputError("SymPy couldn't solve this equation exactly.")
        lo, hi = NUMERIC_RANGE
        roots = numeric_real_roots(f, var)
        if not roots:
            raise ToolInputError("SymPy couldn't solve this exactly, and no real roots were "
                                 f"found numerically in [{lo}, {hi}].")
        steps.append(f"No exact solution was found, so real roots in [{lo}, {hi}] were found "
                     "numerically: sign changes on a fine grid, refined by bisection. Roots "
                     f"outside [{lo}, {hi}], or where the curve touches zero without crossing "
                     "it, may be missed.")
        return sp.FiniteSet(*[sp.Float(r, 15) for r in roots]), True

    def _no_real_solutions(self, f, var, poly):
        message = "No real solutions."
        if poly is not None and poly.degree() > MAX_EXACT_DEGREE:
            return message + f" All {poly.degree()} roots are complex (found numerically)."
        complex_solutions = sp.solveset(f, var, sp.S.Complexes)
        if isinstance(complex_solutions, sp.FiniteSet) and complex_solutions:
            message += f" Complex solutions: {complex_list(complex_solutions)}."
        return message

    # --- calculus ---

    def differentiate(self, f, var):
        v = L(var)
        derivative = sp.diff(f, var)
        try:
            raw, steps = step_engine.derivative_steps(f, var)
            if not step_engine.matches("Derivative", f, raw, derivative):
                raise step_engine.NoSteps("steps don't match SymPy")
        except step_engine.NoSteps:
            raw, steps = derivative, [rf"Differentiate \({L(f)}\) with respect to \({v}\).",
                                      "Steps not available for this derivative.",
                                      rf"Result: \({L(derivative)}\)"]
        simpler = sp.simplify(raw)
        answer = simpler if sp.count_ops(simpler) < sp.count_ops(raw) else raw
        if isinstance(steps[0], Step):
            steps.append(Step("Simplify", L(raw), L(answer),
                              "Tidy up the result." if answer != raw else "Nothing more to simplify."))
        if note := size_note(answer):
            steps.append(note)
        return Result(
            answer=answer,
            answer_latex=L(answer),
            formula=rf"\frac{{d}}{{d{v}}}\left[{L(f)}\right]",
            variables=[(v, "the variable")],
            steps=steps,
            explanation=f"The derivative is the rate of change of the expression as {var} "
                        "changes: the slope of its graph at each point. Each step applies one "
                        "rule to one part of the expression.",
            plot=build_plot(f, var, lines=[(f"f′({v})", answer)]),
        )

    def _antiderivative_steps(self, f, var, antiderivative):
        """(F, steps) from the worked method, or (None, None) if there are none."""
        try:
            worked, steps = step_engine.integral_steps(f, var)
        except step_engine.NoSteps:
            return None, None
        if not step_engine.matches("Integral", f, worked, antiderivative, var):
            return None, None
        return worked, steps

    def integrate(self, f, var, lower, upper):
        if bool(lower.strip()) != bool(upper.strip()):
            raise ToolInputError("Enter both bounds for a definite integral, or neither "
                                 "for an indefinite one.")
        v = L(var)
        antiderivative = sp.integrate(f, var)
        has_closed_form = not antiderivative.has(sp.Integral)
        if not lower.strip():
            return self._indefinite(f, var, antiderivative, has_closed_form)

        a, b = parse_number(lower, "lower bound"), parse_number(upper, "upper bound")
        value = sp.integrate(f, (var, a, b))
        # SymPy's NonElementaryIntegral (no closed form) silently refuses to evalf;
        # a plain Integral with the same arguments evaluates numerically.
        value = value.replace(NonElementaryIntegral, sp.Integral)
        if value.has(sp.nan, sp.zoo):
            raise ToolInputError("The integral is undefined over this interval.")

        worked, steps = (self._antiderivative_steps(f, var, antiderivative) if has_closed_form
                         else (None, None))
        if steps is None:
            steps = [rf"Integrate \({L(f)}\) from \({v} = {L(a)}\) to \({v} = {L(b)}\).",
                     "Steps not available for this integral."]
            if has_closed_form:
                steps.append(rf"Antiderivative: \(F({v}) = {L(antiderivative)}\)")
        F = worked if worked is not None else antiderivative
        if has_closed_form and not value.has(sp.Integral):
            bounds = rf"\left[{L(F)}\right]_{{{L(a)}}}^{{{L(b)}}}"
            at = lambda bound: sp.limit(F, var, bound) if bound.is_infinite else F.subs(var, bound)  # noqa: E731
            F_b, F_a = at(b), at(a)
            continuous = value.is_finite and sp.simplify(F_b - F_a - value) == 0
            if continuous and a.is_finite and b.is_finite:
                steps.append(Step("Evaluate F(b) − F(a)", bounds,
                                  rf"{_paren_latex(F_b)} - {_paren_latex(F_a)} = {L(value)}",
                                  "By the fundamental theorem of calculus, the definite integral "
                                  "is the antiderivative at the upper bound minus its value at "
                                  "the lower bound."))
            elif continuous:
                steps.append(Step("Evaluate the limits", bounds,
                                  rf"{_paren_latex(F_b)} - {_paren_latex(F_a)} = {L(value)}",
                                  "An infinite bound makes this an improper integral: F at ±∞ "
                                  "is the limit of F there."))
            else:
                steps.append("The integrand isn't continuous on the interval, so the "
                             "fundamental theorem doesn't apply directly; SymPy evaluates "
                             "it as an improper integral.")
        if value.has(sp.Integral):
            steps.append("SymPy found no closed form, so the value is computed numerically.")
        elif value.is_infinite:
            steps.append("The integral diverges.")
        if not isinstance(steps[-1], Step):
            steps.append(rf"Result: \({L(value)}\)")
        if note := size_note(value):
            steps.append(note)

        x_range = (-10.0, 10.0)
        area_lo, area_hi = (float(sp.N(bound)) if bound.is_finite else None for bound in (a, b))
        if area_lo is not None and area_hi is not None:
            pad = max(0.25 * abs(area_hi - area_lo), 1.0)
            x_range = (min(area_lo, area_hi) - pad, max(area_lo, area_hi) + pad)
        lo = max(x_range[0], area_lo) if area_lo is not None else x_range[0]
        hi = min(x_range[1], area_hi) if area_hi is not None else x_range[1]
        extra = []
        area_xs = np.linspace(min(lo, hi), max(lo, hi), 200)
        area_ys = _sample(f, var, area_xs) if f.free_symbols == {var} else None
        if area_ys is not None:
            extra.append({"type": "scatter", "mode": "lines", "name": "area", "x": area_xs.tolist(),
                          "y": area_ys, "fill": "tozeroy", "fillcolor": AREA,
                          "line": {"width": 0}})

        return Result(
            answer=value,
            answer_latex=L(value),
            approximation=approximate(value),
            formula=rf"\int_{{{L(a)}}}^{{{L(b)}}} f({v})\,d{v} = F(b) - F(a)",
            variables=[(v, "variable of integration"), ("F", r"an antiderivative: \(F' = f\)"),
                       ("a, b", "lower and upper bounds")],
            steps=steps,
            explanation="The definite integral adds up f over the interval: the area between "
                        "the curve and the axis, counting area below the axis as negative.",
            plot=build_plot(f, var, x_range, extra=extra),
        )

    def _indefinite(self, f, var, antiderivative, has_closed_form):
        v = L(var)
        if not has_closed_form:
            raise ToolInputError("No closed-form antiderivative found. For a numeric value, "
                                 "give bounds for a definite integral.")
        worked, steps = self._antiderivative_steps(f, var, antiderivative)
        if steps is None:
            steps = [rf"Find \(F({v})\) with \(F'({v}) = {L(f)}\).",
                     "Steps not available for this integral.",
                     rf"Antiderivative: \(F({v}) = {L(antiderivative)}\)"]
        else:
            antiderivative = worked  # the form the steps arrive at
            steps.append(Step("Add the constant of integration", L(antiderivative),
                              f"{L(antiderivative)} + C",
                              "Adding any constant gives another antiderivative, because the "
                              "derivative of a constant is 0.", relation=r"\;\to\;"))
        if note := size_note(antiderivative):
            steps.append(note)
        return Result(
            answer=antiderivative,
            answer_latex=f"{L(antiderivative)} + C",
            formula=rf"\int f({v})\,d{v} = F({v}) + C",
            variables=[(v, "variable of integration"),
                       ("C", "any constant: antiderivatives differ only by a constant")],
            steps=steps,
            explanation="An antiderivative reverses differentiation: a function whose "
                        "derivative is the expression you entered.",
            plot=build_plot(f, var, lines=[(f"F({v})", antiderivative)]),
        )

    def limit(self, f, var, point):
        v = L(var)
        p = parse_number(point, "point")
        steps = [rf"Find \(\lim_{{{v} \to {L(p)}}} {L(f)}\)."]
        if p.is_infinite:
            value = sp.limit(f, var, p)
            x_range = (0.0, 50.0) if p > 0 else (-50.0, 0.0)
        else:
            left, right = sp.limit(f, var, p, dir="-"), sp.limit(f, var, p, dir="+")
            if left != right:
                raise ToolInputError(f"The limit does not exist: from the left it is {plain(left)}, "
                                     f"from the right {plain(right)}.")
            value = right
            pf = float(sp.N(p))
            x_range = (pf - 5, pf + 5)
        if isinstance(value, (sp.Limit, sp.AccumBounds)) or value.has(sp.nan):
            raise ToolInputError("The limit does not exist (or SymPy couldn't determine it).")

        if not p.is_infinite:
            direct = f.subs(var, p)
            if direct.is_finite and direct == value:
                steps.append(rf"The expression is continuous there, so substitute "
                             rf"\({v} = {L(p)}\): \({L(direct)}\)")
            else:
                steps.append(rf"Substituting \({v} = {L(p)}\) gives an indeterminate or undefined "
                             "form, so SymPy evaluates the limit with series expansions.")
            steps.append(rf"Left-hand limit = right-hand limit = \({L(value)}\)")
        steps.append(rf"Result: \({L(value)}\)")

        extra = []
        if not p.is_infinite and value.is_finite:
            extra.append(_markers("limit", [float(sp.N(p))], [float(sp.N(value))]))
        return Result(
            answer=value,
            answer_latex=L(value),
            approximation=approximate(value),
            formula=rf"\lim_{{{v} \to {L(p)}}} {L(f)}",
            variables=[(v, "the variable"), (L(p), "the point it approaches")],
            steps=steps,
            explanation=f"The limit is the value the expression gets closer and closer to as {var} "
                        "approaches the point, even if the expression is undefined exactly there.",
            plot=build_plot(f, var, x_range, extra=extra),
        )

    # --- algebra ---

    def simplify(self, f, var):
        return self._rewrite(f, var, sp.simplify(f), "Simplify",
                             "SymPy tries identities (trigonometric, logarithm and power rules, "
                             "cancelling common factors) and keeps the simplest equivalent form.")

    def expand(self, f, var):
        _check_terms(f)
        return self._rewrite(f, var, sp.expand(f), "Expand",
                             "Expanding multiplies out products and powers into a sum of terms.")

    def factor(self, f, var):
        if f.is_Integer:
            return self._factor_integer(int(f))
        _check_terms(f)  # factoring expands first
        return self._rewrite(f, var, sp.factor(f), "Factor",
                             "Factoring writes the expression as a product of factors that "
                             "can't be split further using rational numbers.")

    def _rewrite(self, f, var, answer, verb, explanation):
        steps = [rf"{verb}: \({L(f)}\)"]
        if answer == f:
            steps.append("It's already in that form.")
        steps.append(rf"Result: \({L(answer)}\)")
        if note := size_note(answer):
            steps.append(note)
        return Result(
            answer=answer,
            answer_latex=L(answer),
            approximation=approximate(answer),
            formula=rf"{L(f)} = {L(answer)}",
            variables=[(L(var), "the variable")],
            steps=steps,
            explanation=explanation,
            plot=build_plot(f, var),
        )

    def _factor_integer(self, n):
        if abs(n) <= 1:
            raise ToolInputError(f"{n} has no prime factorization.")
        digits = len(str(abs(n)))
        if digits > MAX_FACTOR_DIGITS:
            raise ToolInputError(f"{digits}-digit integers can take too long to factor "
                                 f"(limit {MAX_FACTOR_DIGITS} digits).")
        factors = sp.factorint(n)  # {prime: exponent}; -1 for negative numbers
        latex = r" \cdot ".join(
            f"{p}^{{{e}}}" if e > 1 else str(p) for p, e in sorted(factors.items())
        )
        steps = [f"Find the prime factors of {n} with SymPy's factorint (trial division, "
                 "then faster methods for large factors)."]
        if factors == {n: 1}:
            steps.append(f"{n} is prime.")
        steps.append(rf"Check: \({latex} = {n}\)")
        return Result(
            answer=factors,
            answer_latex=latex,
            formula=rf"{n} = {latex}",
            variables=[],
            steps=steps,
            explanation="Every integer greater than 1 is a product of primes in exactly one way "
                        "(the fundamental theorem of arithmetic).",
        )


# Words that start a maths query, and the operation they ask for.
_OPERATION_WORDS = (
    (r"(?:the\s+)?derivative\s+of|differentiate|d/dx", "differentiate"),
    (r"(?:the\s+)?(?:integral|antiderivative)\s+of|integrate", "integrate"),
    (r"solve", "solve"),
    (r"simplify", "simplify"),
    (r"factori[sz]e|factor", "factor"),
    (r"expand", "expand"),
    (r"evaluate|calculate|compute|what\s+is|what's", "evaluate"),
)
_MATH_WORDS = PLAIN_FUNCTIONS | PLAIN_CONSTANTS | GREEK_NAMES


@router.detector("maths", priority=90, modes=("text", "math"),
                 examples=("x^2 - 5x + 6 = 0", "derivative of sin(x)^2", "integrate x^2 from 0 to 3"))
def detect_maths(query, mode):
    expression, operation, bounds = query, None, {}
    if mode == "text":
        for pattern, name in _OPERATION_WORDS:
            if match := re.match(rf"(?:{pattern})\s+(.+)$", query, re.IGNORECASE):
                expression, operation = match[1].strip(), name
                break
        expression = expression.rstrip("?").strip()
        if operation == "integrate" and (
                match := re.match(r"(.+?)\s+from\s+(.+?)\s+to\s+(.+)$", expression, re.IGNORECASE)):
            expression, bounds = match[1], {"lower": match[2], "upper": match[3]}
        # English words mean it isn't maths ("hello world" isn't h*e*l*l*o*w*o*r*l*d)
        if any(word.lower() not in _MATH_WORDS for word in re.findall(r"[A-Za-z]{3,}", expression)):
            return None
    try:
        preview = MathEngine().preview(expression=expression)
    except ToolInputError:
        preview = None  # still the engine's job: its error points at the problem
    operation = operation or (preview and preview.suggested) or "simplify"
    values = {"expression": expression, "operation": operation, **bounds}
    return router.Route("math-engine", values, f"Maths · {OPERATIONS[operation]}")
