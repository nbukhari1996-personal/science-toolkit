import math
import re
from decimal import Decimal

import pint

from tools import router
from tools.base import Input, Result, Tool, ToolInputError, format_quantity_long, format_unit, ureg
from tools.registry import register

# Absolute temperature scales: values below absolute zero are impossible.
ABSOLUTE_TEMPERATURE_UNITS = {ureg.kelvin, ureg.degC, ureg.degF, ureg.degR}

ADVANCED = "advanced"

# Curated units per category (Pint unit expressions), most common first.
CATEGORIES = {
    "length": ("Length", [
        "meter", "kilometer", "centimeter", "millimeter", "micrometer", "nanometer", "angstrom",
        "inch", "foot", "yard", "mile", "nautical_mile", "astronomical_unit", "light_year", "parsec",
    ]),
    "mass": ("Mass", [
        "kilogram", "gram", "milligram", "microgram", "tonne", "pound", "ounce", "stone", "dalton",
    ]),
    "time": ("Time", [
        "second", "millisecond", "microsecond", "nanosecond", "minute", "hour", "day", "week", "year",
    ]),
    "temperature": ("Temperature", ["kelvin", "degree_Celsius", "degree_Fahrenheit", "degree_Rankine"]),
    "temperature_difference": ("Temperature difference", [
        "kelvin", "delta_degree_Celsius", "delta_degree_Fahrenheit",
    ]),
    "energy": ("Energy", [
        "joule", "kilojoule", "megajoule", "calorie", "kilocalorie", "watt_hour", "kilowatt_hour",
        "electron_volt", "british_thermal_unit", "erg", "foot_pound",
    ]),
    "pressure": ("Pressure", [
        "pascal", "kilopascal", "megapascal", "bar", "millibar", "atmosphere", "torr",
        "millimeter_Hg", "inch_Hg", "psi",
    ]),
    "speed": ("Speed", ["meter/second", "kilometer/hour", "mile/hour", "foot/second", "knot"]),
    "area": ("Area", [
        "meter**2", "kilometer**2", "centimeter**2", "millimeter**2", "hectare", "acre",
        "foot**2", "inch**2", "yard**2", "mile**2",
    ]),
    "volume": ("Volume", [
        "meter**3", "liter", "milliliter", "centimeter**3", "gallon", "quart", "pint",
        "fluid_ounce", "imperial_gallon", "foot**3", "inch**3",
    ]),
    "force": ("Force", ["newton", "kilonewton", "dyne", "pound_force", "kilogram_force"]),
    "power": ("Power", [
        "watt", "milliwatt", "kilowatt", "megawatt", "horsepower", "metric_horsepower",
        "british_thermal_unit/hour",
    ]),
    "angle": ("Angle", ["radian", "degree", "arcminute", "arcsecond", "turn", "gradian"]),
    "frequency": ("Frequency", ["hertz", "kilohertz", "megahertz", "gigahertz"]),
    "amount": ("Amount of substance", ["mole", "millimole", "micromole"]),
    "density": ("Density", [
        "kilogram/meter**3", "gram/centimeter**3", "gram/liter", "pound/foot**3",
    ]),
}

# Where Pint's own name is ambiguous or its symbol isn't a real symbol.
LABEL_OVERRIDES = {
    "year": "Julian year (a)",
    "british_thermal_unit": "British thermal unit, ISO (Btu)",
    "british_thermal_unit/hour": "British thermal unit/hour, ISO (Btu/h)",
    "gallon": "US gallon (gal)",
    "quart": "US quart (qt)",
    "pint": "US pint (pt)",
    "fluid_ounce": "US fluid ounce (fl oz)",
    "imperial_gallon": "imperial gallon (UK)",
    "foot_pound": "foot-pound (ft·lbf)",
    "pound_force": "pound-force (lbf)",
    "kilogram_force": "kilogram-force (kgf)",
    "psi": "pound-force per square inch (psi)",
    "degree": "degree (°)",
}


SUPERSCRIPTS = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"


def unit_latex(unit):
    """Full unit name as LaTeX text with real exponents, e.g. \\text{meter}^{2}."""
    parts = re.split(f"([{SUPERSCRIPTS}]+)", format_unit(unit))
    digits = str.maketrans(SUPERSCRIPTS, "0123456789-")
    return "".join(
        f"^{{{part.translate(digits)}}}" if i % 2 else rf"\text{{{part}}}"
        for i, part in enumerate(parts)
        if part
    )


def number_latex(x, sig_figs=10):
    """e.g. 0.001, 1.8, 10^{-12}, 2.5 \\times 10^{8}."""
    text = f"{x:.{sig_figs}g}"
    if "e" not in text:
        return text
    mantissa, exponent = text.split("e")
    power = f"10^{{{int(exponent)}}}"
    return power if mantissa == "1" else rf"{mantissa} \times {power}"


def linear_latex(x_latex, a, b):
    """x·a + b, written as plainly as possible: no "× 1", and "- 273.15" rather than "+ -273.15"."""
    text = x_latex if f"{a:.10g}" == "1" else rf"{x_latex} \times {number_latex(a)}"
    if b > 0:
        text += f" + {number_latex(b)}"
    elif b < 0:
        text += f" - {number_latex(-b)}"
    return text


def unit_label(unit):
    """Full name with the symbol in brackets, e.g. "kilometer (km)"."""
    if unit in LABEL_OVERRIDES:
        return LABEL_OVERRIDES[unit]
    parsed = ureg.parse_units(unit)
    name, symbol = format_unit(parsed), f"{parsed:~P}"
    if symbol == name or "_" in symbol:  # Pint has no real symbol for it
        return name
    return f"{name} ({symbol})"


def category_options(values):
    return [(key, label) for key, (label, _units) in CATEGORIES.items()] + [
        (ADVANCED, "Advanced (any Pint unit)")
    ]


def default_unit(position):
    """Default to the category's 1st unit for "from" and 2nd for "to", so they differ."""

    def default(values):
        _label, units = CATEGORIES.get(values.get("category"), ("", []))
        return units[position] if len(units) > position else ""

    return default


def unit_options(values):
    """Units of the selected category, or None (free text) for the advanced option."""
    if values.get("category") == ADVANCED:
        return None
    _label, units = CATEGORIES.get(values.get("category"), ("", []))
    return [(unit, unit_label(unit)) for unit in units]


def parse_unit(text):
    if not text.strip():
        raise ToolInputError("Unknown unit: (empty)")
    try:
        return ureg.parse_units(text)
    except (pint.errors.PintError, ValueError, TypeError):
        raise ToolInputError(f"Unknown unit: {text!r}")


@register
class UnitConverter(Tool):
    slug = "unit-converter"
    name = "Unit converter"
    domain = "units"
    summary = "Convert a quantity between compatible units (length, mass, energy, temperature, ...)."
    inputs = (
        Input("value", "Value", "number", default="1"),
        Input(
            "category", "Quantity", "choice", default="length", options=category_options,
            updates_form=True, help="Advanced: type any Pint unit, e.g. km/h, m^2, delta_degC.",
        ),
        Input("from_unit", "From", "choice", default=default_unit(0), options=unit_options),
        Input("to_unit", "To", "choice", default=default_unit(1), options=unit_options),
    )
    assumptions = (
        "Unit definitions come from Pint; units based on physical constants use "
        "scipy.constants (CODATA 2022) values.",
        "Results are shown to 6 significant figures.",
        "Temperature converts absolute temperatures, which can't be below absolute zero; "
        "use Temperature difference for changes in temperature.",
    )

    def compute(self, value, category, from_unit, to_unit):
        # `category` only filters the dropdowns; the units are checked below either way.
        src, dst = parse_unit(from_unit), parse_unit(to_unit)
        if src.dimensionality != dst.dimensionality:
            raise ToolInputError(
                f"Can't convert {format_unit(src)} {src.dimensionality} "
                f"to {format_unit(dst)} {dst.dimensionality}: different kinds of quantity."
            )

        x = float(value)
        if not math.isfinite(x):
            raise ToolInputError("Value is too large to represent.")
        quantity = ureg.Quantity(x, src)
        if src in ABSOLUTE_TEMPERATURE_UNITS and quantity.to(ureg.kelvin).magnitude < 0:
            raise ToolInputError("Temperature is below absolute zero (0 K), which is impossible.")

        answer = quantity.to(dst)
        if not math.isfinite(answer.magnitude):
            raise ToolInputError("Result is too large to represent.")

        # Every unit conversion is y = a*x + b; b is non-zero only for offset scales (°C, °F).
        b = ureg.Quantity(0, src).to(dst).magnitude
        a = ureg.Quantity(1, src).to(dst).magnitude - b
        given, src_name, dst_name = format_quantity_long(quantity), format_unit(src), format_unit(dst)
        result_text = f"{number_latex(answer.magnitude, 6)}"

        formula = rf"{unit_latex(dst)} = {linear_latex(unit_latex(src), a, b)}"
        if b == 0:
            steps = [
                f"Conversion factor: 1 {src_name} = {a:.10g} {dst_name}",
                rf"Multiply: \({linear_latex(number_latex(x), a, b)} = {result_text}\) {dst_name}",
            ]
            explanation = (
                f"{src_name} and {dst_name} measure the same kind of quantity, so one is just a "
                f"fixed multiple of the other. Multiply by the number of {dst_name} units in one {src_name}."
            )
        else:
            steps = [
                rf"Substitute: \({linear_latex(number_latex(x), a, b)} = {result_text}\) {dst_name}",
            ]
            if f"{a:.10g}" == "1":
                explanation = (
                    f"{src_name} and {dst_name} have the same size of degree but different zero "
                    "points, so converting just shifts the value by the offset."
                )
            else:
                explanation = (
                    f"{src_name} and {dst_name} have different zero points and different degree "
                    "sizes, so converting needs a scale factor and an offset."
                )

        return Result(
            answer=answer,
            formula=formula,
            variables=[],
            steps=[f"Given: {given}"] + steps,
            explanation=explanation,
        )


# "5 ft to m", "convert 3.5 kg to lb", "100 degC in degF", "1e3 m -> km"
_CONVERSION = re.compile(
    r"^(?:convert\s+)?(?P<value>[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?)\s*(?P<from>.+?)"
    r"\s+(?:to|in|into|as|->|→)\s+(?P<to>.+?)\s*\??$",
    re.IGNORECASE,
)


@router.detector("units", priority=10, examples=("5 ft to m", "100 degF in degC", "60 mph in km/h"))
def detect_conversion(query, mode):
    match = _CONVERSION.match(query)
    if not match:
        return None
    try:
        parse_unit(match["from"]), parse_unit(match["to"])
    except ToolInputError:
        return None
    values = {"value": Decimal(match["value"]), "category": ADVANCED,
              "from_unit": match["from"].strip(), "to_unit": match["to"].strip()}
    return router.Route("unit-converter", values, "Unit conversion")
