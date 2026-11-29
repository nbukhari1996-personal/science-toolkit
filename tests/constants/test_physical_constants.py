"""Physical constants come from scipy.constants (CODATA 2022), with source and uncertainty."""

import pytest
from scipy.constants import physical_constants

from tools.base import ToolInputError, ureg
from tools.constants.physical_constants import PhysicalConstants, find_constant, value_latex

tool = PhysicalConstants()


@pytest.mark.parametrize(
    "name, key",
    [
        ("speed of light", "speed of light in vacuum"),
        ("Planck's constant", "Planck constant"),
        ("hbar", "reduced Planck constant"),
        ("Avogadro's number", "Avogadro constant"),
        ("gravitational constant", "Newtonian constant of gravitation"),
        ("gas constant", "molar gas constant"),
        ("permittivity of free space", "vacuum electric permittivity"),
        ("fine-structure constant", "fine-structure constant"),
        ("Fine structure constant", "fine-structure constant"),
        ("electron mass", "electron mass"),
        ("speed of lihgt", "speed of light in vacuum"),  # close typo
    ],
)
def test_find_constant(name, key):
    assert find_constant(name) == key


def test_unknown_constant_suggests_names():
    assert find_constant("banana") is None
    with pytest.raises(ToolInputError, match="Did you mean"):
        tool.compute(name="electron weight")


def test_exact_constant():
    result = tool.compute(name="speed of light")
    assert result.answer.magnitude == 299792458
    assert result.answer.units == ureg.parse_units("m/s")
    assert result.answer_latex.startswith("299792458")
    assert any("exact" in step for step in result.steps)


def test_measured_constant_shows_uncertainty():
    result = tool.compute(name="gravitational constant")
    value, unit, uncertainty = physical_constants["Newtonian constant of gravitation"]
    assert result.answer.magnitude == value
    assert result.answer_latex.startswith(r"6.67430(15) \times 10^{-11}")
    assert any("CODATA 2022" in step and "scipy.constants" in step for step in result.steps)
    assert any("2.2" in step and "10^{-5}" in step for step in result.steps)  # relative 2.2e-5


@pytest.mark.parametrize(
    "value, uncertainty, latex",
    [
        (299792458.0, 0.0, "299792458"),
        (6.62607015e-34, 0.0, r"6.62607015 \times 10^{-34}"),
        (6.6743e-11, 1.5e-15, r"6.67430(15) \times 10^{-11}"),
        (9.1093837139e-31, 2.8e-40, r"9.1093837139(28) \times 10^{-31}"),
        (1.00782503223, 9.2e-11, "1.007825032230(92)"),  # no exponent needed
        # exact but derived (e.g. hbar = h / 2pi): CODATA truncates with "...", and digits past
        # ~15 in a float are binary noise (96485.33212331001)
        (1.0545718176461565e-34, 0.0, r"1.054571817\ldots \times 10^{-34}"),
        (96485.33212331001, 0.0, r"96485.33212\ldots"),
        (0.0028977719551851727, 0.0, r"0.002897771955\ldots"),
    ],
)
def test_value_latex(value, uncertainty, latex):
    assert value_latex(value, uncertainty) == latex
