"""Every Pint unit that is a physical constant must equal the scipy.constants (CODATA) value.

The tolerance (1e-14 relative) only absorbs floating-point rounding: it is more than 10x
below the smallest non-zero CODATA relative uncertainty (electron g factor, ~1.8e-13).
"""

import pytest
from scipy.constants import physical_constants

from tools.base import ureg

# Pint unit name -> scipy.constants key
PINT_TO_CODATA = {
    "speed_of_light": "speed of light in vacuum",
    "planck_constant": "Planck constant",
    "dirac_constant": "reduced Planck constant",
    "elementary_charge": "elementary charge",
    "avogadro_constant": "Avogadro constant",
    "boltzmann_constant": "Boltzmann constant",
    "molar_gas_constant": "molar gas constant",
    "faraday_constant": "Faraday constant",
    "standard_gravity": "standard acceleration of gravity",
    "standard_atmosphere": "standard atmosphere",
    "conventional_josephson_constant": "conventional value of Josephson constant",
    "conventional_von_klitzing_constant": "conventional value of von Klitzing constant",
    "conductance_quantum": "conductance quantum",
    "magnetic_flux_quantum": "mag. flux quantum",
    "josephson_constant": "Josephson constant",
    "von_klitzing_constant": "von Klitzing constant",
    "stefan_boltzmann_constant": "Stefan-Boltzmann constant",
    "first_radiation_constant": "first radiation constant",
    "second_radiation_constant": "second radiation constant",
    "wien_wavelength_displacement_law_constant": "Wien wavelength displacement law constant",
    "wien_frequency_displacement_law_constant": "Wien frequency displacement law constant",
    "newtonian_constant_of_gravitation": "Newtonian constant of gravitation",
    "rydberg_constant": "Rydberg constant",
    "electron_g_factor": "electron g factor",
    "atomic_mass_constant": "atomic mass constant",
    "dalton": "atomic mass constant",
    "electron_mass": "electron mass",
    "proton_mass": "proton mass",
    "neutron_mass": "neutron mass",
    "x_unit_Cu": "Copper x unit",
    "x_unit_Mo": "Molybdenum x unit",
    "angstrom_star": "Angstrom star",
    "fine_structure_constant": "fine-structure constant",
    "vacuum_permeability": "vacuum mag. permeability",
    "vacuum_permittivity": "vacuum electric permittivity",
    "impedance_of_free_space": "characteristic impedance of vacuum",
    "classical_electron_radius": "classical electron radius",
    "thomson_cross_section": "Thomson cross section",
    "bohr": "Bohr radius",
    "hartree": "Hartree energy",
    "electron_volt": "electron volt",
    "bohr_magneton": "Bohr magneton",
    "nuclear_magneton": "nuclear magneton",
}


@pytest.mark.parametrize("pint_name, codata_key", PINT_TO_CODATA.items())
def test_pint_constant_matches_scipy(pint_name, codata_key):
    value, unit, _uncertainty = physical_constants[codata_key]
    pint_value = ureg.Quantity(1, pint_name).to(unit or "dimensionless").magnitude
    assert pint_value == pytest.approx(value, rel=1e-14, abs=0)


def test_aliases_survive_override():
    assert ureg.Quantity(1, "alpha").to("dimensionless").magnitude == pytest.approx(
        physical_constants["fine-structure constant"][0], rel=1e-14
    )
    assert ureg.parse_units("a_0") == ureg.bohr
    assert ureg.parse_units("mu_B") == ureg.bohr_magneton
