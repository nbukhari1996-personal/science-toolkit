"""The constants shown in the reference table (/constants/), grouped into sections.

Only symbols, names and scipy.constants keys live here: every value, unit and uncertainty
is read from scipy.constants (CODATA 2022) when the page is shown. Each entry's slug is its
address, e.g. /constants/planck/.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    slug: str
    symbol: str  # LaTeX
    name: str
    key: str  # scipy.constants.physical_constants key
    search: str = ""  # extra words the filter box should match, e.g. plain-text symbols


SECTIONS = (
    ("universal", "Universal", (
        Entry("speed-of-light", "c", "Speed of light in vacuum", "speed of light in vacuum", "c"),
        Entry("gravitational-constant", "G", "Newtonian constant of gravitation",
              "Newtonian constant of gravitation", "G big g gravitational"),
        Entry("planck", "h", "Planck constant", "Planck constant", "h"),
        Entry("reduced-planck", r"\hbar", "Reduced Planck constant", "reduced Planck constant",
              "hbar ħ"),
    )),
    ("electromagnetic", "Electromagnetic", (
        Entry("elementary-charge", "e", "Elementary charge", "elementary charge", "e electron charge"),
        Entry("vacuum-permittivity", r"\varepsilon_0", "Vacuum electric permittivity",
              "vacuum electric permittivity", "epsilon0 eps0 ε0 electric constant"),
        Entry("vacuum-permeability", r"\mu_0", "Vacuum magnetic permeability",
              "vacuum mag. permeability", "mu0 μ0 magnetic constant"),
    )),
    ("atomic-nuclear", "Atomic & nuclear", (
        Entry("electron-mass", r"m_{\mathrm{e}}", "Electron mass", "electron mass", "me"),
        Entry("proton-mass", r"m_{\mathrm{p}}", "Proton mass", "proton mass", "mp"),
        Entry("neutron-mass", r"m_{\mathrm{n}}", "Neutron mass", "neutron mass", "mn"),
        Entry("fine-structure", r"\alpha", "Fine-structure constant", "fine-structure constant",
              "alpha α"),
        Entry("bohr-radius", "a_0", "Bohr radius", "Bohr radius", "a0"),
        Entry("rydberg", r"R_\infty", "Rydberg constant", "Rydberg constant", "R infinity"),
    )),
    ("physico-chemical", "Physico-chemical", (
        Entry("avogadro", r"N_{\mathrm{A}}", "Avogadro constant", "Avogadro constant",
              "NA avogadro number"),
        Entry("boltzmann", r"k_{\mathrm{B}}", "Boltzmann constant", "Boltzmann constant", "kB k"),
        Entry("gas-constant", "R", "Molar gas constant", "molar gas constant", "R ideal gas"),
        Entry("faraday", "F", "Faraday constant", "Faraday constant", "F"),
        Entry("stefan-boltzmann", r"\sigma", "Stefan–Boltzmann constant", "Stefan-Boltzmann constant",
              "sigma σ stefan boltzmann"),
    )),
    ("other", "Other", (
        Entry("standard-gravity", r"g_{\mathrm{n}}", "Standard acceleration of gravity",
              "standard acceleration of gravity", "g gn standard gravity"),
        Entry("standard-atmosphere", r"\mathrm{atm}", "Standard atmosphere", "standard atmosphere",
              "atm pressure"),
        Entry("atomic-mass-constant", r"m_{\mathrm{u}}", "Atomic mass constant",
              "atomic mass constant", "u amu dalton mu"),
        Entry("electron-volt", r"\mathrm{eV}", "Electron volt", "electron volt", "eV"),
        Entry("bohr-magneton", r"\mu_{\mathrm{B}}", "Bohr magneton", "Bohr magneton", "muB μB"),
        Entry("wien", "b", "Wien wavelength displacement law constant",
              "Wien wavelength displacement law constant", "b wien"),
        Entry("flux-quantum", r"\Phi_0", "Magnetic flux quantum", "mag. flux quantum", "Phi0 Φ0"),
    )),
)

_BY_SLUG = {entry.slug: entry for _id, _title, entries in SECTIONS for entry in entries}
_BY_KEY = {entry.key: entry for entry in _BY_SLUG.values()}


def by_slug(slug):
    return _BY_SLUG.get(slug)


def by_key(key):
    return _BY_KEY.get(key)
