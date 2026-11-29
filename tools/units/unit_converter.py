import math

import pint

from tools.base import Input, Result, Tool, ToolInputError, format_quantity_long, format_unit, ureg
from tools.registry import register

# Absolute temperature scales: values below absolute zero are impossible.
ABSOLUTE_TEMPERATURE_UNITS = {ureg.kelvin, ureg.degC, ureg.degF, ureg.degR}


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
        Input("from_unit", "From unit", "unit", default="inch", help="e.g. inch, km/h, degC, m^2"),
        Input("to_unit", "To unit", "unit", default="cm"),
    )
    assumptions = (
        "Unit definitions come from Pint; units based on physical constants use "
        "scipy.constants (CODATA 2022) values.",
        "Results are shown to 6 significant figures.",
        "degC, degF, K and degR are absolute temperatures; for temperature differences "
        "use delta_degC or delta_degF.",
    )

    def compute(self, value, from_unit, to_unit):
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

        if b == 0:
            formula = r"y = k \cdot x"
            variables = [
                ("x", f"value ({src_name})"),
                ("y", f"value ({dst_name})"),
                ("k", f"conversion factor ({dst_name} per {src_name})"),
            ]
            steps = [
                f"Conversion factor: 1 {src_name} = {a:.10g} {dst_name}",
                f"Multiply: {x:.10g} × {a:.10g} = {format_quantity_long(answer)}",
            ]
            explanation = (
                f"{src_name} and {dst_name} measure the same kind of quantity, so one is just a "
                f"fixed multiple of the other. Multiply by the number of {dst_name} units in one {src_name}."
            )
        else:
            formula = r"y = a \cdot x + b"
            variables = [
                ("x", f"value ({src_name})"),
                ("y", f"value ({dst_name})"),
                ("a", f"scale factor ({dst_name} per {src_name})"),
                ("b", f"offset ({dst_name}): the value of y when x = 0"),
            ]
            steps = [
                f"Relationship: y = {a:.10g} · x + {b:.10g}",
                f"Substitute: {a:.10g} × {x:.10g} + {b:.10g} = {format_quantity_long(answer)}",
            ]
            explanation = (
                f"{src_name} and {dst_name} have different zero points, so converting needs "
                "a scale factor (the degree sizes differ) and an offset (the zeros differ)."
            )

        return Result(
            answer=answer,
            formula=formula,
            variables=variables,
            steps=[f"Given: {given}"] + steps,
            explanation=explanation,
        )
