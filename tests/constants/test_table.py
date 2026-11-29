"""The constants reference table: every row renders, with values straight from scipy.constants."""

import re
from html import unescape

import pytest
from scipy.constants import physical_constants

from tools import router
from tools.constants.catalogue import SECTIONS, by_slug
from tools.constants.physical_constants import value_latex

ENTRIES = [entry for _id, _title, entries in SECTIONS for entry in entries]
HTMX = {"HX-Request": "true"}


def page(client, url="/constants/"):
    response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


def row(html, slug):
    match = re.search(rf'<tr id="{slug}"[^>]*>(.*?)</tr>', html, re.S)
    assert match, slug
    return match[0]


def test_sections_in_order_with_jump_links(client):
    html = page(client)
    titles = [title for _id, title, _entries in SECTIONS]
    assert titles[:4] == ["Universal", "Electromagnetic", "Atomic & nuclear", "Physico-chemical"]
    for section_id, title, _entries in SECTIONS:
        assert f'id="{section_id}"' in html and f'href="#{section_id}"' in html
        assert title.replace("&", "&amp;") in html


def test_requested_constants_are_in_their_sections():
    wanted = {
        "universal": {"speed-of-light", "gravitational-constant", "planck", "reduced-planck"},
        "electromagnetic": {"elementary-charge", "vacuum-permittivity", "vacuum-permeability"},
        "atomic-nuclear": {"electron-mass", "proton-mass", "neutron-mass", "fine-structure",
                           "bohr-radius", "rydberg"},
        "physico-chemical": {"avogadro", "boltzmann", "gas-constant", "faraday", "stefan-boltzmann"},
    }
    for section_id, _title, entries in SECTIONS:
        if section_id in wanted:
            assert {e.slug for e in entries} == wanted[section_id]


def test_every_key_is_a_scipy_constant_and_slugs_are_unique():
    assert all(e.key in physical_constants for e in ENTRIES)
    assert len({e.slug for e in ENTRIES}) == len(ENTRIES)


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e.slug)
def test_every_constant_renders_with_scipy_values(client, entry):
    html = row(page(client), entry.slug)
    value, unit, uncertainty = physical_constants[entry.key]
    assert entry.symbol in unescape(html)  # KaTeX source of the symbol
    assert entry.name in unescape(html)
    assert value_latex(value, uncertainty) in unescape(html)  # value with (uncertainty)
    copy = re.search(r'data-copy="([^"]+)"', html)[1]
    assert float(copy) == value  # the copy button gives the plain value, exactly
    assert ("Exact" if uncertainty == 0 else "Measured") in html


def test_copy_values_are_plain(client):
    html = page(client)
    assert 'data-copy="6.62607015e-34"' in row(html, "planck")
    assert 'data-copy="299792458"' in row(html, "speed-of-light")


def test_uncertainty_in_brackets(client):
    assert r"6.67430(15) \times 10^{-11}" in row(page(client), "gravitational-constant")


def test_filter_and_source_note(client):
    html = page(client)
    assert 'type="search"' in html and "data-constants-filter" in html
    assert "CODATA 2022" in html and "scipy.constants" in html


def test_detail_url_highlights_its_row(client):
    html = page(client, "/constants/planck/")
    assert "is-target" in row(html, "planck")
    assert "is-target" not in row(html, "speed-of-light")


def test_unknown_constant_is_404(client):
    assert client.get("/constants/flux-capacitor/").status_code == 404


def test_rows_link_to_their_own_page(client):
    assert 'href="/constants/planck/"' in row(page(client), "planck")


# --- getting there ---

def test_router_opens_the_table_at_the_row():
    route = router.route("speed of light")
    assert route.redirect == "/constants/speed-of-light/"
    assert by_slug("speed-of-light").key == "speed of light in vacuum"


def test_constant_outside_the_table_is_answered_inline(client):
    assert router.route("muon mass").redirect is None
    html = client.get("/ask/", {"q": "muon mass"}, headers=HTMX).content.decode()
    assert "Physical constant" in html and "1.883531627" in html


def test_homepage_query_redirects(client):
    response = client.get("/ask/", {"q": "Planck's constant"}, headers=HTMX)
    assert response["HX-Redirect"] == "/constants/planck/"
    response = client.get("/", {"q": "Planck's constant"})  # without JavaScript
    assert response.status_code == 302 and response["Location"] == "/constants/planck/"


def test_tool_tile_and_old_url_lead_to_the_table(client):
    assert 'href="/constants/"' in client.get("/").content.decode()
    response = client.get("/tools/physical-constants/")
    assert response.status_code == 302 and response["Location"] == "/constants/"
