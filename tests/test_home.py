import re
from urllib.parse import urlparse

from tools import registry
from tools.categories import CATEGORIES
from tools.resources import RESOURCES

HTMX = {"HX-Request": "true"}


def home(client, **params):
    return client.get("/", params).content.decode()


def ask(client, query, mode="text"):
    return client.get("/ask/", {"q": query, "mode": mode}, headers=HTMX).content.decode()


# --- page ---

def test_home_has_query_box_examples_and_all_categories(client):
    html = home(client)
    assert 'name="q"' in html and "data-math-toggle" in html
    assert 'data-query="5 ft to m"' in html and 'data-query="speed of light"' in html
    for category in CATEGORIES:
        assert category.name.replace("&", "&amp;") in html and category.icon in html


def test_built_tools_show_as_tiles_and_empty_categories_say_coming_soon(client):
    html = home(client)
    for url in ("/tools/math-engine/", "/tools/unit-converter/", "/constants/"):
        assert f'href="{url}"' in html
    assert html.count("Tools coming soon.") == 4  # physics, chemistry, CS, biology


def test_resources_are_external_links_in_a_new_tab(client):
    html = home(client)
    for links in RESOURCES.values():
        for resource in links:
            tag = re.search(rf'<a href="{re.escape(resource["url"])}"[^>]*>', html)
            assert tag, resource["name"]
            assert 'target="_blank"' in tag[0] and 'rel="noopener noreferrer"' in tag[0]
    assert html.count("↗") == sum(len(links) for links in RESOURCES.values())


def test_every_tool_belongs_to_a_category():
    domains = {d for c in CATEGORIES for d in c.domains}
    for group in registry.all_by_domain().values():
        for tool in group:
            assert tool.domain in domains, tool.slug


def test_resources_data_is_complete():
    slugs = {c.slug for c in CATEGORIES}
    for slug, links in RESOURCES.items():
        assert slug in slugs
        for resource in links:
            assert resource["name"] and resource["description"]
            assert urlparse(resource["url"]).scheme in ("http", "https")


def test_mathlive_version_matches_the_tool_page(client):
    pinned = re.findall(r"mathlive@[\d.]+/mathlive\.min\.js", home(client))
    assert pinned and pinned == re.findall(r"mathlive@[\d.]+/mathlive\.min\.js",
                                           client.get("/tools/math-engine/").content.decode())


# --- answers ---

def test_unit_conversion_answer(client):
    html = ask(client, "5 ft to m")
    assert "Unit conversion" in html and "1.524 m" in html
    assert "Open in Unit converter" in html


def test_constant_opens_its_row_in_the_table(client):
    response = client.get("/ask/", {"q": "speed of light", "mode": "text"}, headers=HTMX)
    assert response["HX-Redirect"] == "/constants/speed-of-light/"


def test_maths_answer(client):
    html = ask(client, "x^2 - 5x + 6 = 0")
    assert "Maths · Solve" in html and r"x = 2,\quad x = 3" in html


def test_maths_editor_answer(client):
    html = ask(client, r"\int_{0}^{\pi}\sin x\,\mathrm{d}x", mode="math")
    assert "Maths · Evaluate" in html and r"\(\displaystyle 2\)" in html


def test_unrecognised_query_suggests_examples(client):
    html = ask(client, "hello world")
    assert "I can't compute that yet." in html and 'data-query="5 ft to m"' in html


def test_tool_errors_are_shown(client):
    html = ask(client, "5 kg to m")
    assert "alert-danger" in html and "Can&#x27;t convert" in html


def test_empty_query_shows_nothing(client):
    assert ask(client, "  ").strip() == ""


def test_answer_without_javascript(client):
    html = home(client, q="5 ft to m")
    assert "1.524 m" in html and 'value="5 ft to m"' in html


def test_open_in_tool_prefills_it(client):
    html = ask(client, "5 ft to m")
    url = re.search(r'href="(/tools/unit-converter/\?[^"]+)"', html)[1].replace("&amp;", "&")
    page = client.get(url).content.decode()
    assert 'value="ft"' in page and 'value="m"' in page and 'value="5"' in page
