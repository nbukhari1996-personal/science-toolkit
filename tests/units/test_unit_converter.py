"""Reference values are exact by definition (SI / international yard and pound agreement)
or from NIST SP 811, Appendix B."""

from decimal import Decimal

import pytest

from tools.base import ToolInputError, ureg
from tools.units.unit_converter import ADVANCED, CATEGORIES, UnitConverter, unit_label, unit_options


def convert(value, from_unit, to_unit, category=ADVANCED):
    return UnitConverter().compute(
        value=Decimal(value), category=category, from_unit=from_unit, to_unit=to_unit
    )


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


@pytest.mark.parametrize(
    "from_unit, to_unit, formula",
    [
        ("pascal", "kilopascal", r"\text{kilopascal} = \text{pascal} \times 0.001"),
        ("inch", "centimeter", r"\text{centimeter} = \text{inch} \times 2.54"),
        ("meter**2", "centimeter**2",
         r"\text{centimeter}^{2} = \text{meter}^{2} \times 10000"),
        ("kilometer/hour", "meter/second",
         r"\text{meter/second} = \text{kilometer/hour} \times 0.2777777778"),
        ("nanometer", "kilometer", r"\text{kilometer} = \text{nanometer} \times 10^{-12}"),
        ("light_year", "meter",
         r"\text{meter} = \text{light year} \times 9.460730473 \times 10^{15}"),
        ("meter", "meter", r"\text{meter} = \text{meter}"),
        # offset scales: a negative offset is subtraction, and "× 1" is left out
        ("kelvin", "degree_Celsius", r"\text{degree Celsius} = \text{kelvin} - 273.15"),
        ("degree_Celsius", "kelvin", r"\text{kelvin} = \text{degree Celsius} + 273.15"),
        ("degree_Celsius", "degree_Fahrenheit",
         r"\text{degree Fahrenheit} = \text{degree Celsius} \times 1.8 + 32"),
        ("degree_Fahrenheit", "degree_Celsius",
         r"\text{degree Celsius} = \text{degree Fahrenheit} \times 0.5555555556 - 17.77777778"),
    ],
)
def test_formula_uses_unit_names_and_numbers(from_unit, to_unit, formula):
    assert convert("1", from_unit, to_unit).formula == formula


def test_no_abstract_variable_list():
    assert convert("12", "inch", "cm").variables == []


def test_multiplicative_steps():
    result = convert("12", "inch", "cm")
    assert result.steps == [
        "Given: 12 inch",
        "Conversion factor: 1 inch = 2.54 centimeter",
        r"Multiply: \(12 \times 2.54 = 30.48\) centimeter",
    ]


def test_offset_steps_subtract_negative_offsets():
    result = convert("300", "kelvin", "degC")
    assert result.steps[-1] == r"Substitute: \(300 - 273.15 = 26.85\) degree Celsius"
    assert not any("+ -" in step for step in result.steps)


def test_offset_explanation_matches_degree_sizes():
    assert "same size of degree" in convert("300", "kelvin", "degC").explanation
    assert "different degree sizes" in convert("100", "degC", "degF").explanation


def test_labels_and_steps_use_full_unit_names():
    result = convert("100", "degC", "degF")
    assert result.steps[0] == "Given: 100 degree Celsius"
    assert result.steps[-1] == r"Substitute: \(100 \times 1.8 + 32 = 212\) degree Fahrenheit"
    assert result.answer_display == "212 °F"  # the answer itself stays in symbols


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


# --- curated dropdown lists ---

EXPECTED_DIMENSIONS = {
    "length": "[length]",
    "mass": "[mass]",
    "time": "[time]",
    "temperature": "[temperature]",
    "temperature_difference": "[temperature]",
    "energy": "[mass] * [length] ** 2 / [time] ** 2",
    "pressure": "[mass] / [length] / [time] ** 2",
    "speed": "[length] / [time]",
    "area": "[length] ** 2",
    "volume": "[length] ** 3",
    "force": "[mass] * [length] / [time] ** 2",
    "power": "[mass] * [length] ** 2 / [time] ** 3",
    "angle": "dimensionless",
    "frequency": "1 / [time]",
    "amount": "[substance]",
    "density": "[mass] / [length] ** 3",
}


def test_every_category_has_an_expected_dimension():
    assert set(CATEGORIES) == set(EXPECTED_DIMENSIONS)


@pytest.mark.parametrize("category", CATEGORIES)
def test_category_units_parse_and_match_dimension(category):
    _label, units = CATEGORIES[category]
    assert len(units) == len(set(units)) >= 2
    for unit in units:
        assert ureg.parse_units(unit).dimensionality == ureg.get_dimensionality(
            EXPECTED_DIMENSIONS[category]
        ), unit


@pytest.mark.parametrize(
    "unit, label",
    [
        ("kilometer", "kilometer (km)"),
        ("degree_Celsius", "degree Celsius (°C)"),
        ("delta_degree_Fahrenheit", "delta degree Fahrenheit (Δ°F)"),
        ("meter**2", "meter² (m²)"),
        ("kilometer/hour", "kilometer/hour (km/h)"),
        ("stone", "stone"),  # no symbol: no brackets
        ("metric_horsepower", "metric horsepower"),  # Pint's "symbol" is just the name
        ("gallon", "US gallon (gal)"),
        ("year", "Julian year (a)"),
    ],
)
def test_unit_labels(unit, label):
    assert unit_label(unit) == label


def test_unit_options_follow_category():
    mass = dict(unit_options({"category": "mass"}))
    assert mass["kilogram"] == "kilogram (kg)"
    assert "inch" not in mass
    assert unit_options({"category": ADVANCED}) is None
    assert unit_options({"category": "nonsense"}) == []


@pytest.mark.parametrize(
    "value, category, from_unit, to_unit, expected",
    [
        ("1", "length", "nautical_mile", "meter", 1852),  # exact
        ("1", "length", "light_year", "meter", 9460730472580800),  # exact (Julian year, IAU)
        ("1", "speed", "knot", "kilometer/hour", 1.852),  # exact
        ("1", "area", "acre", "meter**2", 4046.8564224),  # exact (international acre)
        ("1", "volume", "gallon", "liter", 3.785411784),  # exact (US gallon)
        ("1", "energy", "kilowatt_hour", "megajoule", 3.6),  # exact
        ("760", "pressure", "torr", "atmosphere", 1),  # exact
        ("1", "pressure", "psi", "pascal", 6894.757293168),  # NIST SP 811
        ("1", "power", "horsepower", "watt", 745.69987158227022),  # NIST SP 811, 550 ft·lbf/s
        ("1", "force", "kilogram_force", "newton", 9.80665),  # exact
        ("180", "angle", "degree", "radian", 3.141592653589793),
        ("1", "time", "year", "day", 365.25),  # Julian year
        ("1", "density", "gram/centimeter**3", "kilogram/meter**3", 1000),
    ],
)
def test_curated_reference_values(value, category, from_unit, to_unit, expected):
    result = convert(value, from_unit, to_unit, category)
    assert result.answer.magnitude == pytest.approx(expected, rel=1e-12)
