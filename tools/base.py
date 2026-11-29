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
    """Raised by compute() to reject invalid input; the message is shown to the user."""


@dataclass(frozen=True)
class Input:
    name: str
    label: str
    kind: str  # "number" (parsed to Decimal), "text", or "choice"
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


@dataclass
class Result:
    answer: Any  # a pint.Quantity, or a SymPy object for exact math results
    formula: str  # LaTeX
    variables: list[tuple[str, str]]  # (LaTeX symbol, meaning with units)
    steps: list[str]  # plain text; may contain inline LaTeX as \( ... \)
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
