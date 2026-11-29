"""Look up physical constants: CODATA 2022 values from scipy.constants, with uncertainty."""

import difflib
import re
from decimal import ROUND_DOWN, Decimal

from scipy.constants import physical_constants

from tools import router
from tools.constants import catalogue
from tools.base import Input, Result, Tool, ToolInputError, ureg
from tools.registry import register

SOURCE = "CODATA 2022 recommended value, from scipy.constants"
EXACT_DIGITS = 10  # exact values with more digits (derived ones, like hbar) end in "..."

# Everyday names -> scipy.constants keys (the keys themselves also match)
ALIASES = {
    "speed of light": "speed of light in vacuum",
    "light speed": "speed of light in vacuum",
    "reduced planck constant": "reduced Planck constant",
    "hbar": "reduced Planck constant",
    "h bar": "reduced Planck constant",
    "avogadro": "Avogadro constant",
    "avogadro number": "Avogadro constant",
    "boltzmann": "Boltzmann constant",
    "gravitational constant": "Newtonian constant of gravitation",
    "newton constant": "Newtonian constant of gravitation",
    "big g": "Newtonian constant of gravitation",
    "gas constant": "molar gas constant",
    "ideal gas constant": "molar gas constant",
    "universal gas constant": "molar gas constant",
    "electron charge": "elementary charge",
    "charge of an electron": "elementary charge",
    "mass of an electron": "electron mass",
    "mass of a proton": "proton mass",
    "mass of a neutron": "neutron mass",
    "permittivity of free space": "vacuum electric permittivity",
    "vacuum permittivity": "vacuum electric permittivity",
    "electric constant": "vacuum electric permittivity",
    "permeability of free space": "vacuum mag. permeability",
    "vacuum permeability": "vacuum mag. permeability",
    "magnetic constant": "vacuum mag. permeability",
    "standard gravity": "standard acceleration of gravity",
    "atomic mass unit": "atomic mass constant",
    "dalton": "atomic mass constant",
}


def _normal(text):
    """Lower case, without "what is", "the", possessive 's and punctuation."""
    text = text.lower().strip().replace("’", "'")
    text = re.sub(r"^(what is|what's|whats|value of)\s+", "", text)
    text = re.sub(r"^the\s+", "", text)
    text = text.replace("'s", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


_INDEX = {_normal(key): key for key in physical_constants}
_INDEX.update({_normal(alias): key for alias, key in ALIASES.items()})


def find_constant(text, cutoff=0.85):
    """The scipy.constants key for a name, alias or close misspelling of one; else None."""
    name = _normal(text)
    if name in _INDEX:
        return _INDEX[name]
    close = difflib.get_close_matches(name, _INDEX, n=1, cutoff=cutoff)
    return _INDEX[close[0]] if close else None


def suggestions(text):
    names = difflib.get_close_matches(_normal(text), _INDEX, n=3, cutoff=0.5)
    return list(dict.fromkeys(_INDEX[n] for n in names))


def value_latex(value, uncertainty):
    """CODATA style: exact values in full, measured ones with the standard uncertainty in the
    last two digits, e.g. 6.67430(15) × 10^{-11}."""
    v = Decimal(repr(value))
    digits = ""
    if uncertainty:
        u = Decimal(repr(uncertainty))
        last = u.adjusted() - 1  # the place of the uncertainty's second significant digit
        if round(u.scaleb(-last)) >= 100:
            last += 1
        v = v.quantize(Decimal(1).scaleb(last))
        digits = f"({round(u.scaleb(-last))})"
    else:
        v = v.normalize()
        if len(v.as_tuple().digits) > EXACT_DIGITS:  # truncated like CODATA, not rounded
            v = v.quantize(Decimal(1).scaleb(v.adjusted() - EXACT_DIGITS + 1), rounding=ROUND_DOWN)
            digits = r"\ldots"
    exponent = v.adjusted()
    if -3 <= exponent <= 9:
        return f"{v:f}{digits}"
    return rf"{v.scaleb(-exponent):f}{digits} \times 10^{{{exponent}}}"


def _scientific(x, figures=2):
    mantissa, exponent = f"{x:.{figures - 1}e}".split("e")
    return rf"{mantissa} \times 10^{{{int(exponent)}}}"


def unit_latex(unit):
    """scipy.constants unit strings ("m^3 kg^-1 s^-2") as LaTeX."""
    parts = []
    for token in unit.split():
        base, _, exponent = token.partition("^")
        base = r"\Omega" if base == "ohm" else rf"\mathrm{{{base}}}"
        parts.append(f"{base}^{{{exponent}}}" if exponent else base)
    return r"\,".join(parts)


@register
class PhysicalConstants(Tool):
    slug = "physical-constants"
    name = "Physical constants"
    domain = "constants"
    summary = "CODATA 2022 values of physical constants, with units and uncertainty."
    inputs = (
        Input("name", "Constant", "text", default="speed of light", wide=True,
              help="e.g. Planck constant, electron mass, gravitational constant"),
    )
    assumptions = (
        "Values are the CODATA 2022 recommended values, from scipy.constants.",
        "Digits in brackets are the standard uncertainty in the last digits: "
        "6.67430(15) means 6.67430 ± 0.00015.",
    )

    def url(self):
        from django.urls import reverse

        return reverse("constants")

    def compute(self, name):
        key = find_constant(name)
        if key is None:
            close = suggestions(name)
            hint = (f" Did you mean: {', '.join(close)}?" if close
                    else " Try e.g. speed of light, Planck constant or electron mass.")
            raise ToolInputError(f"Unknown constant {name.strip()!r}.{hint}")
        value, unit, uncertainty = physical_constants[key]
        units = rf"\ {unit_latex(unit)}" if unit else ""
        shown = value_latex(value, uncertainty) + units
        steps = [f"{key[0].upper()}{key[1:]}: {SOURCE}."]
        if uncertainty == 0:
            steps.append("This value is exact: it is fixed by the definition of the SI units "
                         "(since 2019), so it has no uncertainty.")
        else:
            steps.append(rf"Standard uncertainty: \(\pm {_scientific(uncertainty)}{units}\), a "
                         rf"relative uncertainty of \({_scientific(uncertainty / abs(value))}\).")
        return Result(
            answer=ureg.Quantity(value, unit or "dimensionless"),
            answer_latex=shown,
            formula=rf"\text{{{key}}} = {shown}",
            variables=[],
            steps=steps,
            explanation="Physical constants are fixed numbers of nature. Some are exact because "
                        "the SI units are defined by them; the others are measured, and the "
                        "uncertainty says how precisely.",
        )


@router.detector("constants", priority=20, examples=("speed of light", "Planck constant"))
def detect_constant(query, mode):
    if re.search(r"[\d=^+*/]", query) or (key := find_constant(query)) is None:
        return None
    entry = catalogue.by_key(key)  # constants in the reference table open at their row there
    if entry:
        from django.urls import reverse

        redirect = reverse("constant_detail", args=[entry.slug])
    else:
        redirect = None
    return router.Route("physical-constants", {"name": query}, "Physical constant", redirect)
