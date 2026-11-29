r"""Convert what the math editor (MathLive) produces into the engine's plain-text syntax.

Covers what the input UI can produce: \frac, \sqrt, powers, \left( \right), |x|, \sin and
other functions, \pi, e, \infty, Greek letters, \cdot and \times, and an integral, limit
or sum as the whole expression. Plain text such as "sin(x)*x^2" passes through unchanged
in meaning, so the engine keeps one parser (math_engine.parse) with its safety checks.

Errors carry `highlight`: the input LaTeX with the offending part boxed in red.
"""

import functools
import re
from dataclasses import dataclass

import sympy as sp

from tools.base import ToolInputError

FUNCTIONS = {  # LaTeX command -> engine function name
    r"\sin": "sin", r"\cos": "cos", r"\tan": "tan", r"\cot": "cot", r"\sec": "sec",
    r"\csc": "csc", r"\arcsin": "asin", r"\arccos": "acos", r"\arctan": "atan",
    r"\sinh": "sinh", r"\cosh": "cosh", r"\tanh": "tanh",
    r"\ln": "ln", r"\log": "log", r"\exp": "exp",
}
PLAIN_FUNCTIONS = {"sin", "cos", "tan", "cot", "sec", "csc", "asin", "acos", "atan",
                   "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "exp", "ln", "log",
                   "sqrt", "abs"}
CONSTANTS = {r"\pi": "pi", r"\infty": "oo", r"\exponentialE": "e"}
PLAIN_CONSTANTS = {"pi", "oo", "inf"}
GREEK = {  # LaTeX command -> SymPy symbol name ("lambda" is a Python keyword)
    **{rf"\{name}": name for name in (
        "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota",
        "kappa", "mu", "nu", "xi", "rho", "sigma", "tau", "upsilon", "phi", "chi", "psi",
        "omega")},
    r"\lambda": "lamda", r"\varepsilon": "epsilon", r"\vartheta": "theta",
    r"\varphi": "phi", r"\varrho": "rho", r"\varsigma": "sigma",
}
GREEK_NAMES = set(GREEK.values())
OPERATORS = {"+": "+", "-": "-", "*": "*", "/": "/", "=": "=",
             r"\cdot": "*", r"\times": "*", r"\div": "/"}
SPACES = {r"\,", r"\!", r"\;", r"\:", r"\ ", r"\quad", r"\qquad", r"\limits", r"\nolimits"}
FRACTIONS = {r"\frac", r"\dfrac", r"\tfrac"}
ABS_BARS = {"|", r"\vert", r"\lvert", r"\rvert", r"\mid"}
OPEN_DELIMITERS = {"(": "paren", "[": "paren", r"\lbrack": "paren", **{b: "abs" for b in ABS_BARS}}
TO_ARROWS = {r"\to", r"\rightarrow", r"\longrightarrow"}

_NAMES = PLAIN_FUNCTIONS | PLAIN_CONSTANTS | GREEK_NAMES
_TOKEN = re.compile(r"\\[A-Za-z]+|\\.|[A-Za-z]+|\d+\.?\d*|\.\d+|\s+|.")


@dataclass
class Interpreted:
    kind: str  # "expression", "integral", "limit" or "sum"
    body: str  # plain text; an expression may contain one "=" (an equation)
    var: str = ""  # the integration / limit / summation variable
    lower: str = ""
    upper: str = ""
    point: str = ""


@dataclass
class _Token:
    text: str
    start: int
    end: int


def _tokens(latex):
    tokens = []
    for match in _TOKEN.finditer(latex):
        text, start = match.group(), match.start()
        if text.isspace():
            continue
        called = latex[match.end():match.end() + 1] == "("
        if text.isalpha() and len(text) > 1 and text not in _NAMES and not called:
            # adjacent letters are separate variables multiplied together, as in written maths
            tokens += [_Token(c, start + i, start + i + 1) for i, c in enumerate(text)]
        else:
            tokens.append(_Token(text, start, match.end()))
    return tokens


def displayable(latex):
    """The editor's LaTeX made renderable by KaTeX: empty boxes as squares, its own e and d."""
    latex = re.sub(r"\\placeholder(\[[^\]]*\])?\{\}", r"\\square ", latex)
    return latex.replace(r"\exponentialE", r"\mathrm{e}").replace(r"\differentialD", r"\mathrm{d}")


def interpret(latex):
    """Interpreted form of the editor's LaTeX (or plain text); ToolInputError if invalid."""
    return _Converter(latex).convert()


class _Converter:
    def __init__(self, latex):
        self.src = latex
        self.toks = _tokens(latex)
        self.i = 0

    # --- errors ---

    def fail(self, message, token=None, *, span=None):
        """Raise with the input marked: at `token`, inside `span` (start, end), or at the end."""
        mark = lambda inner: rf"\textcolor{{#dc3545}}{{\boxed{{{inner}}}}}"  # noqa: E731
        if span is not None:
            highlight = self.src[:span[0]] + mark(r"\;?\;") + self.src[span[1]:]
        elif token is not None:
            escaped = {"_": r"\_", "{": r"\{", "}": r"\}", "^": r"\hat{}"}
            simple = not token.text.startswith((r"\left", r"\right"))
            inner = escaped.get(token.text, token.text) if simple else r"\;?\;"
            highlight = self.src[:token.start] + mark(inner) + self.src[token.end:]
        else:
            highlight = self.src + r"\," + mark(r"\;?\;")
        raise ToolInputError(message, highlight=displayable(highlight))

    # --- token access ---

    def peek(self):
        while self.i < len(self.toks) and self.toks[self.i].text in SPACES:
            self.i += 1
        return self.toks[self.i].text if self.i < len(self.toks) else None

    def take(self):
        self.peek()
        token = self.toks[self.i]
        self.i += 1
        return token

    # --- whole input ---

    def convert(self):
        first = self.peek()
        if first is None:
            raise ToolInputError("Enter an expression.")
        if first == r"\int":
            return self.integral()
        if first == r"\lim":
            return self.limit()
        if first == r"\sum":
            return self.summation()
        return Interpreted("expression", self.sequence(top=True))

    def sequence(self, stops=(), top=False):
        """Operands joined by operators, up to a stop token or the end."""
        out, last, last_op = [], "start", None
        while (text := self.peek()) is not None and text not in stops:
            if text in OPERATORS:
                token, op = self.take(), OPERATORS[text]
                if last == "start" and op not in "+-":
                    self.fail(f"Something is missing before '{token.text}'.", token)
                if last == "operator" and op != "-":
                    self.fail("Two operators in a row.", token)
                out.append(f" {op} ")
                last, last_op = "operator", token
            else:
                out.append(self.operand())
                last = "operand"
        if last == "operator":
            self.fail(f"Something is missing after '{last_op.text}'.", None if top else last_op)
        if top and last == "start":
            raise ToolInputError("Enter an expression.")
        return "".join(out)

    # --- operands ---

    def operand(self, powers=True):
        token = self.take()
        text = token.text
        if re.fullmatch(r"\d+\.?\d*|\.\d+", text):
            result = text
        elif text.isalpha():
            called = self.src[token.end:token.end + 1] == "("
            if text in PLAIN_FUNCTIONS:
                result = self.function(text, token)
            elif called and text in GREEK_NAMES:
                self.fail(f"'{text}' is the Greek letter, not a function; write {text}*(...) "
                          "for a product.", token)
            elif called and len(text) > 1:  # e.g. erf(x): an unknown function, not e*r*f*x
                self.fail(f"Unknown function '{text}'.", token)
            else:
                result = text
        elif text == "{":
            result = f"({self.group(token, '}')})"
        elif text == "(":
            result = f"({self.group(token, ')')})"
        elif text in ABS_BARS:
            result = f"abs({self.group(token, ABS_BARS)})"
        elif text == r"\left":
            result = self.left(token)
        elif text in FRACTIONS:
            numerator, denominator = self.argument(token), self.argument(token)
            result = f"(({numerator})/({denominator}))"
        elif text == r"\sqrt":
            index = self.root_index()
            radicand = self.argument(token)
            result = f"sqrt({radicand})" if index is None else f"(({radicand})^(1/({index})))"
        elif text in FUNCTIONS:
            result = self.function(FUNCTIONS[text], token)
        elif text == r"\operatorname":
            name = self.braced_word(token)
            if name not in PLAIN_FUNCTIONS:
                self.fail(f"Unknown function '{name}'.", token)
            result = self.function(name, token)
        elif text in CONSTANTS:
            result = CONSTANTS[text]
        elif text == r"\mathrm":
            if self.braced_word(token) != "e":
                self.fail("Only e can be written upright here.", token)
            result = "e"
        elif text in GREEK:
            result = GREEK[text]
        elif text == r"\placeholder":
            start = token.start
            while self.peek() in ("[", "{"):  # \placeholder[id]{}
                closer = "]" if self.peek() == "[" else "}"
                while self.i < len(self.toks) and self.take().text != closer:
                    pass
            self.fail("Fill in the empty box.", span=(start, self.toks[self.i - 1].end))
        elif text in (r"\int", r"\lim", r"\sum"):
            self.fail("An integral, limit or sum must be the whole expression.", token)
        elif text == "_":
            self.fail("Subscripts aren't supported here.", token)
        elif text == "^":
            self.fail("A power needs something before it.", token)
        elif text in ("}", ")", "]", r"\right"):
            self.fail(f"Unmatched '{text}'.", token)
        elif text == ",":
            self.fail("Enter one equation or expression at a time (no commas).", token)
        else:
            self.fail(f"'{text}' isn't supported.", token)
        while powers and self.peek() == "^":
            result = f"({result})^({self.script(self.take())})"
        return f" {result} "

    def group(self, opener, closers):
        closers = {closers} if isinstance(closers, str) else closers
        content = self.sequence(stops=closers)
        if self.peek() not in closers:
            closing = next(iter(sorted(closers)))
            self.fail(f"Missing closing '{closing}'.", opener)
        closer = self.take()
        if not content.strip():
            self.fail("Fill in the empty box.", span=(opener.end, closer.start))
        return content

    def left(self, token):
        if self.i >= len(self.toks):
            self.fail(r"Missing delimiter after \left.", token)
        delimiter = self.take()
        kind = OPEN_DELIMITERS.get(delimiter.text, "paren" if delimiter.text == "." else None)
        if kind is None:
            self.fail(f"'{delimiter.text}' brackets aren't supported.", delimiter)
        content = self.sequence(stops={r"\right"})
        if self.peek() != r"\right":
            self.fail(r"Missing \right.", token)
        right = self.take()
        if self.i < len(self.toks):
            self.take()  # the closing delimiter
        if not content.strip():
            self.fail("Fill in the empty box.", span=(delimiter.end, right.start))
        return f"abs({content})" if kind == "abs" else f"({content})"

    def argument(self, owner):
        """{...} or a single token, as the argument of \\frac, \\sqrt, ..."""
        if self.peek() is None:
            self.fail("Something is missing here.", None)
        if self.peek() == "{":
            return self.group(self.take(), "}")
        return self.operand(powers=False)

    def root_index(self):
        if self.peek() != "[":
            return None
        return self.group(self.take(), "]")

    def script(self, caret):
        """The exponent after ^: {...}, (...), a number, or one symbol."""
        text = self.peek()
        if text is None:
            self.fail("Missing exponent.", caret)
        if text in ("{", "("):
            opener = self.take()
            return self.group(opener, "}" if text == "{" else ")")
        if text == "-":
            self.take()
            return f"-{self.operand(powers=False)}"
        return self.operand()  # a^b^c means a^(b^c)

    def braced_word(self, owner):
        if self.peek() != "{":
            self.fail("Expected a name in braces.", owner)
        self.take()
        word = ""
        while (text := self.peek()) not in ("}", None):
            word += self.take().text
        if text is None:
            self.fail("Missing closing '}'.", owner)
        self.take()
        return word

    def function(self, name, token):
        power = None
        if name == "log" and self.peek() == "_":  # \log_{b} x
            base = self.argument(self.take())
            argument = self.function_argument(name, token)
            return f"(log({argument})/log({base}))"
        if self.peek() == "^":  # \sin^{2} x means (sin x)^2
            power = self.script(self.take())
        argument = self.function_argument(name, token)
        result = f"{name}({argument})"
        return f"({result})^({power})" if power else result

    def function_argument(self, name, token):
        if self.peek() in ("(", "{", r"\left"):
            return self.operand(powers=False)
        parts = []  # \sin 2x: the argument is the product that follows
        while (text := self.peek()) is not None and (
                re.fullmatch(r"\d+\.?\d*|\.\d+", text) or (text.isalpha() and text not in PLAIN_FUNCTIONS)
                or text in GREEK or text in CONSTANTS):
            parts.append(self.operand())
        if not parts:
            self.fail(f"{name} needs something to apply to.", token)
        return "".join(parts)

    # --- integral, limit, sum ---

    def integral(self):
        sign = self.take()
        lower = upper = None
        for _ in range(2):
            if self.peek() == "_":
                lower = self.argument(self.take())
            elif self.peek() == "^":
                upper = self.argument(self.take())
        if (lower is None) != (upper is None):
            self.fail("Give both bounds of the integral, or neither.", sign)
        var, d_start = self.differential()
        everything, self.toks = self.toks, self.toks[:d_start]  # the body stops before dx
        body = self.sequence()
        self.toks = everything
        if not body.strip():
            self.fail("Fill in what to integrate.", span=(self.toks[d_start].start,) * 2)
        return Interpreted("integral", body, var, lower or "", upper or "")

    def differential(self):
        """Find the trailing dx (dx, \\mathrm{d}x, \\differentialD x); return (var, index)."""
        j = len(self.toks) - 1
        while j >= 0 and self.toks[j].text in SPACES:
            j -= 1
        var = self.toks[j].text if j >= 0 else ""
        name = GREEK.get(var, var)
        k = j - 1
        texts = [t.text for t in self.toks]
        if name and (len(name) == 1 and name.isalpha() or name in GREEK_NAMES) and k >= 0:
            if texts[k] in ("d", r"\differentialD"):
                return name, k
            if texts[k - 3:k + 1] == [r"\mathrm", "{", "d", "}"]:
                return name, k - 3
        self.fail("Add the differential at the end of the integral, e.g. dx.", None)

    def limit(self):
        word = self.take()
        if self.peek() != "_":
            self.fail("Write the limit as lim with x → a underneath (use the lim button).", None)
        self.take()
        if self.peek() != "{":
            self.fail("Write the limit as lim with x → a underneath (use the lim button).", word)
        opener = self.take()
        var = self.variable(opener)
        if self.peek() not in TO_ARROWS:
            self.fail("Write the limit as x → a.", opener)
        self.take()
        point = self.sequence(stops={"}"})
        if self.peek() != "}" or not point.strip():
            self.fail("Fill in the point the variable approaches.", opener)
        self.take()
        return Interpreted("limit", self.sequence(top=True), var, point=point)

    def summation(self):
        sigma = self.take()
        if self.peek() != "_":
            self.fail("Write the sum with n = start underneath (use the Σ button).", sigma)
        self.take()
        if self.peek() != "{":
            self.fail("Write the sum with n = start underneath (use the Σ button).", sigma)
        opener = self.take()
        var = self.variable(opener)
        if self.peek() != "=":
            self.fail("Write the start as n = 1.", opener)
        self.take()
        lower = self.sequence(stops={"}"})
        if self.peek() != "}" or not lower.strip():
            self.fail("Fill in where the sum starts.", opener)
        self.take()
        if self.peek() != "^":
            self.fail("Fill in where the sum ends (∞ for an infinite sum).", sigma)
        upper = self.argument(self.take())
        return Interpreted("sum", self.sequence(top=True), var, lower=lower, upper=upper)

    def variable(self, opener):
        token = self.take() if self.peek() is not None else None
        name = GREEK.get(token.text, token.text) if token else ""
        if not (len(name) == 1 and name.isalpha() or name in GREEK_NAMES):
            self.fail("Expected a variable such as x or n.", token or opener)
        return name


# --- showing results ---

MAX_LATEX = 20_000  # characters of LaTeX per displayed result; longer results are shortened


@functools.lru_cache(maxsize=64)
def _latex(expr):
    """sp.latex, cached: a large result is shown in several places (answer, steps, formula)."""
    return sp.latex(expr)


def display(expr, limit=MAX_LATEX):
    """LaTeX for expr, shortened past `limit` characters: a long sum shows its first terms
    and its last one; anything else becomes a note."""
    text = _latex(expr)
    if len(text) <= limit:
        return text
    if isinstance(expr, sp.Add):
        terms = expr.as_ordered_terms()
        last = sp.latex(terms[-1])
        last = f" - {last[1:]}" if last.startswith("-") else f" + {last}"
        for count in (4, 3, 2, 1):
            short = sp.latex(sp.Add(*terms[:count], evaluate=False)) + r" + \cdots" + last
            if len(short) <= limit:
                return short
    return rf"\text{{(too long to display: {len(text):,} characters)}}"
