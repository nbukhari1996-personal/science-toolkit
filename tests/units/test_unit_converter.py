"""Reference values are exact by definition (SI / international yard and pound agreement)
or from NIST SP 811, Appendix B."""

from decimal import Decimal

import pytest

from tools.base import ToolInputError, ureg
from tools.units.unit_converter import UnitConverter


def convert(value, from_unit, to_unit):
    return UnitConverter().compute(value=Decimal(value), from_unit=from_unit, to_unit=to_unit)


@pytest.mark.parametrize(
    "value, from_unit, to_unit, expected",
    [
        ("1", "inch", "meter", 0.0254),  # exact
        ("1", "mile", "kilometer", 1.609344),  # exact
        ("1", "pound", "kilogram", 0.45359237),  # exact
        ("1", "calorie", "joule", 4.184),  # thermochemical calorie, exact
        ("1", "atm", "pascal", 101325),  # exact
        ("1", "pound_force", "newton", 4.4482216152605),  # NIST SP 811
        ("36", "km/h", "m/s", 10),
        ("1", "m^2", "cm^2", 10000),
        ("0", "degC", "kelvin", 273.15),  # exact
        ("100", "degC", "degF", 212),
        ("-40", "degC", "degF", -40),
        ("32", "degF", "degC", 0),
        ("0", "meter", "centimeter", 0),
        ("-5", "meter", "centimeter", -500),  # negative lengths are valid (e.g. displacement)
        ("-10", "delta_degC", "delta_degF", -18),  # temperature differences can be negative
        ("1e300", "meter", "kilometer", 1e297),
        ("1e-300", "kilometer", "meter", 1e-297),
    ],
)
def test_reference_values(value, from_unit, to_unit, expected):
    result = convert(value, from_unit, to_unit)
    assert result.answer.magnitude == pytest.approx(expected, rel=1e-12, abs=1e-12)
    assert result.answer.units == ureg.parse_units(to_unit)


def test_display_uses_short_units_and_six_sig_figs():
    assert convert("12", "inch", "cm").answer_display == "30.48 cm"
    assert convert("100", "degC", "degF").answer_display == "212 °F"
    assert convert("1", "foot", "mm").answer_display == "304.8 mm"


def test_multiplicative_conversion_shows_factor():
    result = convert("12", "inch", "cm")
    assert result.formula == r"y = k \cdot x"
    assert any("1 inch = 2.54 centimeter" in step for step in result.steps)


def test_labels_and_steps_use_full_unit_names():
    result = convert("100", "degC", "degF")
    assert ("x", "value (degree Celsius)") in result.variables
    assert result.steps[0] == "Given: 100 degree Celsius"
    assert result.steps[-1].endswith("= 212 degree Fahrenheit")
    assert result.answer_display == "212 °F"  # the answer itself stays in symbols


def test_temperature_conversion_shows_offset_formula():
    result = convert("100", "degC", "degF")
    assert result.formula == r"y = a \cdot x + b"
    assert any("1.8" in step and "32" in step for step in result.steps)


@pytest.mark.parametrize(
    "value, from_unit, to_unit, message",
    [
        ("1", "meter", "second", "Can't convert"),
        ("1", "kg", "joule", "Can't convert"),
        ("1", "furlongz", "meter", "Unknown unit"),
        ("1", "meter", "", "Unknown unit"),
        ("1", "2 m", "cm", "Unknown unit"),
        ("1", "m)", "cm", "Unknown unit"),
        ("-300", "degC", "kelvin", "absolute zero"),
        ("-1", "kelvin", "degC", "absolute zero"),
        ("-500", "degF", "degC", "absolute zero"),
        ("1e400", "meter", "kilometer", "too large"),
        ("1e308", "kilometer", "millimeter", "too large"),
    ],
)
def test_rejects_invalid_input(value, from_unit, to_unit, message):
    with pytest.raises(ToolInputError, match=message):
        convert(value, from_unit, to_unit)
