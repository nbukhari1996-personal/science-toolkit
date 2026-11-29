"""Pint unit registry whose constant-based units match scipy.constants (CODATA).

Pint and SciPy both use CODATA 2022, but Pint derives some constants from others
(e.g. the Bohr radius from alpha, m_e, hbar and c). CODATA publishes each constant as its
own rounded value, so those derived ones differ from SciPy by ~1e-11 relative.

Pint can't reliably redefine a unit once loaded (its conversion cache goes stale), so we
substitute SciPy's values into Pint's own definition text and load that once.
tests/test_constants.py checks every constant-based unit against SciPy.
"""

from pathlib import Path

import pint
from scipy.constants import physical_constants

# Pint unit name -> scipy.constants key, for units whose Pint value differs from SciPy's.
CODATA_OVERRIDES = {
    "fine_structure_constant": "fine-structure constant",
    "vacuum_permeability": "vacuum mag. permeability",
    "vacuum_permittivity": "vacuum electric permittivity",
    "impedance_of_free_space": "characteristic impedance of vacuum",
    "classical_electron_radius": "classical electron radius",
    "thomson_cross_section": "Thomson cross section",
    "bohr": "Bohr radius",
    "bohr_magneton": "Bohr magneton",
    "nuclear_magneton": "nuclear magneton",
}

PINT_DIR = Path(pint.__file__).parent


def _codata_definition(key):
    value, unit, _uncertainty = physical_constants[key]
    return f"{value!r} * {unit}" if unit else repr(value)


def _override(lines):
    """Replace the definition (but keep the symbol and aliases) of each overridden unit."""
    for line in lines:
        name, sep, rest = line.partition("=")
        name = name.strip()
        if sep and name in CODATA_OVERRIDES:
            _old_definition, has_aliases, aliases = rest.partition("=")
            line = f"{name} = {_codata_definition(CODATA_OVERRIDES[name])}"
            if has_aliases:
                line += f" ={aliases}"
        yield line


def build_unit_registry():
    constants = (PINT_DIR / "constants_en.txt").read_text(encoding="utf-8")
    text = (PINT_DIR / "default_en.txt").read_text(encoding="utf-8")
    text = text.replace("@import constants_en.txt", constants)
    registry = pint.UnitRegistry(None)
    registry.load_definitions(list(_override(text.splitlines())))
    return registry
