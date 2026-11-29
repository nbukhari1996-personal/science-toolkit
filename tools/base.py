"""Shared interface every tool follows: inputs -> compute() -> Result."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pint

from tools.unit_registry import build_unit_registry

# One registry for the whole app: quantities from different registries can't be mixed.
ureg = build_unit_registry()
# Quantities unpickled in another process (see tools/worker.py) must attach to this registry.
pint.set_application_registry(ureg)

DISPLAY_SIG_FIGS = 6


class ToolInputError(ValueError):
    """Raised by compute() to reject invalid input; the message is shown to the user.

    `highlight` is optional LaTeX of the input with the problem marked, shown under it."""

    def __init__(self, message, highlight=None):
        super().__init__(message)
        self.highlight = highlight


@dataclass(frozen=True)
class Input:
    name: str
    label: str
    kind: str  # "number" (parsed to Decimal), "text", "choice", or "math" (a math editor; LaTeX)
    # A value, or a function of the earlier inputs' values (e.g. a unit for the chosen category).
    default: str | Callable[[dict[str, str]], str] = ""
    help: str = ""
    # For "choice": given the current input values, return [(value, label), ...],
    # or None to show a free-text box instead.
    options: Callable[[dict[str, str]], list[tuple[str, str]] | None] | None = None
    # Changing this input re-renders the form (for options that depend on it).
    updates_form: bool = False
    required: bool = True
    # Show this input only when the function of the current values returns True.
    shown_if: Callable[[dict[str, str]], bool] | None = None
    wide: bool = False  # give the input a full-width row
    placeholder: str = ""
    as_buttons: bool = False  # "choice" only: one submit button per option instead of a select


@dataclass
class Step:
    """One worked step: a named rule turning `before` into `after` (both LaTeX)."""

    rule: str
    before: str
    after: str
    why: str = ""  # plain language; may contain inline LaTeX as \( ... \)
    relation: str = "="  # LaTeX between before and after, e.g. r"\to" when they aren't equal

    def __str__(self):
        return f"{self.rule}: {self.before} {self.relation} {self.after}"


@dataclass
class Preview:
    """How a tool reads the current input, shown live while typing."""

    latex: str
    note: str = ""  # e.g. "variable: x"
    suggested: str | None = None  # the option an as_buttons input should highlight


@dataclass
class Result:
    answer: Any  # a pint.Quantity, or a SymPy object for exact math results
    formula: str  # LaTeX
    variables: list[tuple[str, str]]  # (LaTeX symbol, meaning with units)
    steps: list["str | Step"]  # Step objects, or plain-text notes (may contain \( ... \))
    explanation: str
    plot: dict[str, Any] | None = None  # Plotly figure dict
    answer_latex: str | None = None  # shown instead of answer_display when set
    approximation: str | None = None  # numeric value of an exact answer, e.g. "1.41421"

    @property
    def answer_display(self) -> str:
        if isinstance(self.answer, pint.Quantity):
            return format_quantity(self.answer)
        return str(self.answer)


class Tool:
    slug: str
    name: str
    domain: str  # math, physics, chemistry, units, stats
    summary: str
    inputs: tuple[Input, ...] = ()
    assumptions: tuple[str, ...] = ()
    examples: tuple[tuple[str, str, str], ...] = ()  # (label, option of the buttons input, input)
    has_preview = False  # True if preview() is implemented

    def preview(self, **values) -> Preview | None:
        raise NotImplementedError

    def url(self):
        """Where the tool's page is (a tool may provide its own page instead of the form)."""
        from django.urls import reverse  # tools also run outside Django (worker, benchmark)

        return reverse("tool_detail", args=[self.slug])

    def compute(self, **values) -> Result:
        raise NotImplementedError


def format_quantity(q: pint.Quantity, sig_figs: int = DISPLAY_SIG_FIGS) -> str:
    """Short form for answers, e.g. "30.48 cm"."""
    return f"{q:.{sig_figs}g~P}"


def format_quantity_long(q: pint.Quantity, sig_figs: int = DISPLAY_SIG_FIGS) -> str:
    """Full unit names for labels and steps, e.g. "30.48 centimeter"."""
    return f"{q:.{sig_figs}gP}".replace("_", " ")


def format_unit(u: pint.Unit) -> str:
    """Full unit name, e.g. "degree Celsius", "kilometer/hour"."""
    return f"{u:P}".replace("_", " ")
