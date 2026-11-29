r"""Worked, step-by-step derivatives and integrals.

Each step names the rule, shows the expression before and after it (LaTeX) and says why in
plain language. Derivatives come from a recursive differentiator that records every rule
it applies; integrals come from SymPy's integral_steps method tree, converted to the same
form. Callers check the final result against SymPy's own answer before showing the steps.
"""

import logging

import sympy as sp
from sympy.integrals import manualintegrate as mi

from tools.base import Step
from tools.math.latex import display as L

log = logging.getLogger(__name__)
MAX_STEPS = 60  # longer worked solutions aren't readable; show just the answer


class NoSteps(Exception):
    """No step-by-step method for this input (the answer is still shown)."""


def _paren(e):
    """LaTeX of e, in brackets if it's a sum (for use as a factor)."""
    return rf"\left({L(e)}\right)" if isinstance(e, sp.Add) else L(e)


def _lower_first(text):
    return text[0].lower() + text[1:]


def _u_symbol(*exprs):
    """u, or w if u is already used."""
    used = {str(s) for e in exprs for s in e.free_symbols}
    return sp.Symbol("w" if "u" in used else "u")


class _Recorder:
    def __init__(self):
        self.steps = []

    def add(self, rule, before, after, why):
        self.steps.append(Step(rule, before, after, why))
        if len(self.steps) > MAX_STEPS:
            raise NoSteps("too many steps")

    def merge_constant(self, mark, constant, before, after, rule_word="Constant multiple"):
        """Fold `c · (one simple step)` into a single step; return False if not simple."""
        child = self.steps[mark:]
        if len(child) != 1:
            return False
        why = child[0].why + rf" A constant factor stays in front: \({L(constant)}\) here."
        self.steps[mark:] = [Step(f"{rule_word} and {_lower_first(child[0].rule)}", before, after, why)]
        return True


# --- derivatives ---

FUNCTION_NAMES = {
    sp.sin: "sin", sp.cos: "cos", sp.tan: "tan", sp.cot: "cot", sp.sec: "sec", sp.csc: "csc",
    sp.asin: "arcsin", sp.acos: "arccos", sp.atan: "arctan",
    sp.sinh: "sinh", sp.cosh: "cosh", sp.tanh: "tanh", sp.log: "ln", sp.exp: "exp",
}


def derivative_steps(f, var):
    """(derivative, steps) for f; raises NoSteps if a part has no step rule."""
    recorder = _Derivative(var, f)
    return recorder.d(f), recorder.steps


class _Derivative(_Recorder):
    def __init__(self, var, f):
        super().__init__()
        self.x, self.v, self.u = var, L(var), _u_symbol(f)

    def D(self, e, var=None):
        return rf"\frac{{d}}{{d{L(var or self.x)}}}\left[{L(e)}\right]"

    def d(self, e):
        x = self.x
        if not e.has(x):
            self.add("Constant rule", self.D(e), "0",
                     "A constant doesn't change, so its rate of change is 0.")
            return sp.Integer(0)
        if e == x:
            self.add("Power rule", self.D(e), "1",
                     rf"\({self.v} = {self.v}^1\), so the power rule gives \(1 \cdot {self.v}^0 = 1\).")
            return sp.Integer(1)
        if isinstance(e, sp.Add):
            return self.sum(e)
        if isinstance(e, sp.Mul):
            return self.product_or_quotient(e)
        if isinstance(e, sp.Pow):
            return self.power(e)
        if type(e) in FUNCTION_NAMES and len(e.args) == 1:
            return self.function(e)
        raise NoSteps(f"no derivative rule for {type(e).__name__}")

    def sum(self, e):
        terms = e.as_ordered_terms()
        signed = [(-1, -t) if t.could_extract_minus_sign() else (1, t) for t in terms]
        split = ""
        for i, (sign, term) in enumerate(signed):
            joiner = (" - " if sign < 0 else " + ") if i else ("-" if sign < 0 else "")
            split += joiner + self.D(term)
        self.add("Sum and difference rule", self.D(e), split,
                 "The derivative of a sum or difference is the sum or difference of the "
                 "derivatives, so each term is differentiated on its own.")
        total = sp.Add(*[sign * self.d(term) for sign, term in signed])
        self.add("Combine", split, L(total), "Put the derivatives of the terms back together.")
        return total

    def product_or_quotient(self, e):
        x = self.x
        constant = sp.Mul(*[a for a in e.args if not a.has(x)])
        factors = [a for a in e.args if a.has(x)]
        if constant != 1:
            return self.constant_multiple(constant, sp.Mul(*factors), e)
        numerator = [a for a in factors if not (isinstance(a, sp.Pow) and a.exp.is_negative)]
        denominator = [1 / a for a in factors if isinstance(a, sp.Pow) and a.exp.is_negative]
        if numerator and denominator:
            return self.quotient(sp.Mul(*numerator), sp.Mul(*denominator), e)
        return self.product(factors[0], sp.Mul(*factors[1:]), e)

    def constant_multiple(self, c, u, e):
        mark = len(self.steps)
        result = c * self.d(u)
        if self.merge_constant(mark, c, self.D(e), L(result)):
            return result
        self.steps.insert(mark, Step("Constant multiple rule", self.D(e), rf"{_paren(c)} \cdot {self.D(u)}",
                                     "A constant factor can be taken outside the derivative."))
        self.add("Combine", rf"{_paren(c)} \cdot {self.D(u)}", L(result),
                 "Multiply the derivative by the constant.")
        return result

    def product(self, u, v, e):
        split = rf"{self.D(u)} \cdot {_paren(v)} + {_paren(u)} \cdot {self.D(v)}"
        self.add("Product rule", self.D(e), split,
                 rf"This is a product \(u\,v\) with \(u = {L(u)}\) and \(v = {L(v)}\). "
                 r"The product rule says \((u\,v)' = u'\,v + u\,v'\).")
        result = self.d(u) * v + u * self.d(v)
        self.add("Combine", split, L(result), "Put the two derivatives into the product rule.")
        return result

    def quotient(self, u, v, e):
        square = rf"{L(v)}^{{2}}" if v.is_Symbol else rf"\left({L(v)}\right)^{{2}}"
        split = rf"\frac{{{self.D(u)} \cdot {_paren(v)} - {_paren(u)} \cdot {self.D(v)}}}{{{square}}}"
        self.add("Quotient rule", self.D(e), split,
                 rf"This is a quotient \(u/v\) with \(u = {L(u)}\) and \(v = {L(v)}\). "
                 r"The quotient rule says \((u/v)' = (u'\,v - u\,v')/v^2\).")
        du, dv = self.d(u), self.d(v)
        result = (du * v - u * dv) / v**2
        self.add("Combine", split, L(result), "Put the two derivatives into the quotient rule.")
        return result

    def power(self, e):
        x, base, n = self.x, e.base, e.exp
        if not n.has(x):
            if base == x:
                result = n * x ** (n - 1)
                self.add("Power rule", self.D(e), L(result),
                         rf"Bring the power down and lower it by one: "
                         rf"\(\frac{{d}}{{d{self.v}}}{self.v}^n = n\,{self.v}^{{n-1}}\), here with \(n = {L(n)}\).")
                return result
            return self.chain(e, lambda u: u**n, base, "Power rule",
                              r"Bring the power down and lower it by one: \((u^n)' = n\,u^{n-1}\).")
        if not base.has(x):
            why = rf"\((a^u)' = a^u \ln a\) for a constant base, here \(a = {L(base)}\)."
            if n == x:
                result = e * sp.log(base)
                self.add("Exponential rule", self.D(e), L(result), why)
                return result
            return self.chain(e, lambda u: base**u, n, "Exponential rule", why)
        rewritten = sp.exp(n * sp.log(base), evaluate=False)  # SymPy would turn it back into a power
        self.add("Logarithmic differentiation", self.D(e), self.D(rewritten),
                 rf"The variable is in both the base and the exponent, so write "
                 rf"\({L(e)} = e^{{{L(n * sp.log(base))}}}\) and differentiate that instead.")
        return self.d(rewritten).subs(rewritten, e)  # back to the original power

    def function(self, e):
        func, inner = type(e), e.args[0]
        rule = "Exponential rule" if func is sp.exp else f"Derivative of {FUNCTION_NAMES[func]}"
        if inner == self.x:
            result = sp.diff(e, self.x)
            self.add(rule, self.D(e), L(result), _function_why(func, self.x))
            return result
        return self.chain(e, func, inner, rule, _function_why(func, self.u))

    def chain(self, e, outer_of, inner, outer_rule, outer_why):
        u = self.u
        outer = outer_of(u)
        du = rf"\frac{{d}}{{d{L(u)}}}"
        self.add("Chain rule", self.D(e),
                 rf"{du}\left[{L(outer)}\right] \cdot {self.D(inner)}, \quad \text{{where }} {L(u)} = {L(inner)}",
                 rf"\({L(e)}\) is a function inside a function: the outer function \({L(outer)}\) "
                 rf"is applied to the inner function \({L(u)} = {L(inner)}\). Differentiate the outer "
                 rf"one with respect to \({L(u)}\), differentiate the inner one, and multiply.")
        d_outer = sp.diff(outer, u)
        self.add(outer_rule, rf"{du}\left[{L(outer)}\right]", L(d_outer), outer_why)
        d_inner = self.d(inner)
        result = d_outer.subs(u, inner) * d_inner
        self.add("Multiply", rf"\left.{_paren(d_outer)} \cdot {_paren(d_inner)}\right|_{{{L(u)} = {L(inner)}}}",
                 L(result), rf"Multiply the two derivatives and put \({L(inner)}\) back in place of \({L(u)}\).")
        return result


def _function_why(func, s):
    """Why the standard derivative of func(s) is what it is."""
    if func is sp.exp:
        return rf"\(e^{{{L(s)}}}\) is its own derivative."
    if func is sp.log:
        return rf"The derivative of \(\ln {L(s)}\) is \(\frac{{1}}{{{L(s)}}}\)."
    return (rf"A standard derivative: \(\frac{{d}}{{d{L(s)}}}{L(func(s))} = "
            rf"{L(sp.diff(func(s), s))}\).")


# --- integrals ---

ATOMIC_RULES = {
    mi.ConstantRule: ("Constant rule", r"The integral of a constant \(c\) is \(c\) times the variable."),
    mi.PowerRule: ("Power rule", r"Raise the power by one and divide by the new power: "
                                 r"\(\int u^n\,du = \frac{u^{n+1}}{n+1}\) (for \(n \ne -1\))."),
    mi.ReciprocalRule: ("Reciprocal rule", r"\(\int \frac{1}{u}\,du = \ln u\) (strictly \(\ln|u|\) "
                                           r"when \(u\) can be negative)."),
    mi.ExpRule: ("Exponential rule", r"\(e^u\) is its own integral; for another base \(a\), "
                                     r"divide by \(\ln a\)."),
    mi.SinRule: ("Integral of sin", r"\(\int \sin u\,du = -\cos u\)."),
    mi.CosRule: ("Integral of cos", r"\(\int \cos u\,du = \sin u\)."),
    mi.Sec2Rule: ("Integral of sec²", r"\(\int \sec^2 u\,du = \tan u\)."),
    mi.Csc2Rule: ("Integral of csc²", r"\(\int \csc^2 u\,du = -\cot u\)."),
    mi.SecTanRule: ("Integral of sec·tan", r"\(\int \sec u \tan u\,du = \sec u\)."),
    mi.CscCotRule: ("Integral of csc·cot", r"\(\int \csc u \cot u\,du = -\csc u\)."),
    mi.ArctanRule: ("Arctangent form", r"Integrals of the form \(\int \frac{du}{a + b u^2}\) "
                                       r"give an arctangent."),
    mi.ArcsinRule: ("Arcsine form", r"\(\int \frac{du}{\sqrt{1 - u^2}} = \arcsin u\)."),
    mi.ErfRule: ("Error function", r"\(e^{-u^2}\) has no elementary antiderivative; it is written "
                                   r"with the error function \(\operatorname{erf}\)."),
    mi.SiRule: ("Sine integral", r"\(\frac{\sin u}{u}\) has no elementary antiderivative; it is "
                                 r"written with the sine integral \(\operatorname{Si}\)."),
}


def integral_steps(f, var):
    """(antiderivative, steps) for f; raises NoSteps if SymPy has no step method for it."""
    try:
        rule = mi.integral_steps(f, var)
    except Exception as e:  # SymPy raises various errors for integrands it can't handle
        raise NoSteps(str(e))
    recorder = _Integral(var)
    return recorder.walk(rule), recorder.steps


class _Integral(_Recorder):
    def __init__(self, var):
        super().__init__()
        self.names = {}  # SymPy's dummy variables -> readable symbols (u, θ)
        self.var = var

    def L(self, e):
        return L(sp.sympify(e).xreplace(self.names))

    def I(self, integrand, variable):
        body = self.L(integrand)
        if isinstance(integrand, sp.Add):
            body = rf"\left({body}\right)"
        return rf"\int {body}\,d{self.L(variable)}"

    def walk(self, r):
        before = self.I(r.integrand, r.variable)
        if isinstance(r, mi.AlternativeRule):
            return self.walk(r.alternatives[0])
        if isinstance(r, mi.ConstantTimesRule):
            return self.constant_times(r, before)
        if isinstance(r, mi.AddRule):
            return self.add_rule(r, before)
        if isinstance(r, mi.URule):
            return self.substitution(r, before)
        if isinstance(r, mi.PartsRule):
            return self.parts(r, before)
        if isinstance(r, (mi.RewriteRule, mi.CompleteSquareRule)):
            return self.rewrite(r, before)
        if isinstance(r, mi.CyclicPartsRule):
            result = r.eval()
            self.add("Integration by parts (twice)", before, self.L(result),
                     "Integrating by parts twice brings back the original integral; solving that "
                     "equation for it gives the result.")
            return result
        if isinstance(r, mi.TrigSubstitutionRule):
            self.names[r.theta] = sp.Symbol("theta")
            result = r.eval()
            self.add("Trigonometric substitution", before, self.L(result),
                     rf"Substitute \({self.L(r.variable)} = {self.L(r.func)}\) to turn the root into a "
                     "trigonometric expression, integrate, then substitute back.")
            return result
        if isinstance(r, mi.AtomicRule):
            rule, why = ATOMIC_RULES.get(type(r), ("Standard integral",
                                                   "A standard integral from the table of known forms."))
            result = r.eval()
            self.add(rule, before, self.L(result), why)
            return result
        raise NoSteps(f"no step rule for {type(r).__name__}")

    def constant_times(self, r, before):
        mark = len(self.steps)
        result = r.constant * self.walk(r.substep)
        if self.merge_constant(mark, r.constant, before, self.L(result)):
            return result
        inside = rf"{_paren(r.constant)} {self.I(r.other, r.variable)}"
        self.steps.insert(mark, Step("Constant multiple rule", before, inside,
                                     "A constant factor can be taken outside the integral."))
        self.add("Combine", inside, self.L(result), "Multiply the integral by the constant.")
        return result

    def add_rule(self, r, before):
        split = " + ".join(self.I(s.integrand, s.variable) for s in r.substeps)
        self.add("Sum and difference rule", before, split,
                 "The integral of a sum or difference is the sum or difference of the integrals.")
        result = sp.Add(*[self.walk(s) for s in r.substeps])
        self.add("Combine", split, self.L(result), "Put the integrals of the terms back together.")
        return result

    def substitution(self, r, before):
        self.names[r.u_var] = _u_symbol(r.integrand)
        u = self.L(r.u_var)
        du = sp.diff(r.u_func, r.variable)
        self.add("Substitution", before,
                 rf"{self.I(r.substep.integrand, r.u_var)}, \quad \text{{with }} {u} = {self.L(r.u_func)},"
                 rf"\ d{u} = {self.L(du)}\,d{self.L(r.variable)}",
                 rf"Let \({u}\) be the inner expression \({self.L(r.u_func)}\): its derivative "
                 rf"\({self.L(du)}\) appears in the integrand, so the integral is simpler in \({u}\).")
        in_u = self.walk(r.substep)
        result = in_u.subs(r.u_var, r.u_func)
        self.add("Substitute back", self.L(in_u), self.L(result),
                 rf"Replace \({u}\) by \({self.L(r.u_func)}\) to return to \({self.L(r.variable)}\).")
        return result

    def parts(self, r, before):
        x = r.variable
        v = r.v_step.eval()
        du = sp.diff(r.u, x)
        rest = rf"\int {_paren(v * du)}\,d{self.L(x)}" if v * du != 0 else "0"
        split = rf"{self.L(r.u * v)} - {rest}"
        self.add("Integration by parts", before, split,
                 rf"Choose \(u = {self.L(r.u)}\) (simpler once differentiated: \(du = {self.L(du)}\,"
                 rf"d{self.L(x)}\)) and \(dv = {self.L(r.dv)}\,d{self.L(x)}\), so "
                 rf"\(v = {self.L(v)}\). Then \(\int u\,dv = u\,v - \int v\,du\).")
        self.walk(r.v_step)  # finding v
        second = self.walk(r.second_step) if r.second_step is not None else sp.Integer(0)
        result = r.u * v - second
        self.add("Combine", split, self.L(result), "Put the pieces into the parts formula.")
        return result

    def rewrite(self, r, before):
        x = r.variable
        if isinstance(r, mi.CompleteSquareRule):
            rule, why = "Complete the square", "Complete the square so the integral matches a standard form."
        elif r.integrand.is_rational_function(x) and sp.simplify(r.rewritten - sp.apart(r.integrand, x)) == 0:
            rule, why = "Partial fractions", ("Split the fraction into simpler fractions, each of which "
                                              "is easy to integrate.")
        else:
            rule, why = "Rewrite using an identity", ("Rewrite the integrand in an equivalent form "
                                                      "that is easier to integrate.")
        self.add(rule, before, self.I(r.rewritten, x), why)
        return self.walk(r.substep)


def matches(kind, f, claimed, expected, var=None):
    """Check worked steps against SymPy; log and return False if they disagree.

    For antiderivatives (var given) two correct answers may differ by a constant, so they
    must have the same derivative f and differ by something free of var."""
    if var is None:
        ok = sp.simplify(claimed - expected) == 0
    else:
        ok = (sp.simplify(sp.diff(claimed, var) - f) == 0
              and not sp.simplify(claimed - expected).has(var))
    if not ok:
        log.warning("%s steps for %s don't match SymPy: %s vs %s", kind, f, claimed, expected)
    return ok
