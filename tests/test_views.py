URL = "/tools/unit-converter/"
HTMX = {"HX-Request": "true"}


def test_index_lists_tools(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Unit converter" in response.content


def test_tool_page_renders_form(client):
    response = client.get(URL)
    assert response.status_code == 200
    assert b'name="from_unit"' in response.content


def test_unknown_tool_is_404(client):
    assert client.get("/tools/nope/").status_code == 404


def test_htmx_post_returns_result_partial(client):
    response = client.post(URL, {"value": "12", "from_unit": "inch", "to_unit": "cm"}, headers=HTMX)
    html = response.content.decode()
    assert response.status_code == 200
    assert "30.48 cm" in html
    assert r"y = k \cdot x" in html
    assert "<html" not in html  # partial only


def test_plain_post_renders_full_page(client):
    response = client.post(URL, {"value": "12", "from_unit": "inch", "to_unit": "cm"})
    html = response.content.decode()
    assert "<html" in html and "30.48 cm" in html


def test_incompatible_units_show_error(client):
    response = client.post(URL, {"value": "1", "from_unit": "m", "to_unit": "s"}, headers=HTMX)
    html = response.content.decode()
    assert "Can&#x27;t convert" in html
    assert "nan" not in html.lower()


def test_non_numeric_value_shows_error(client):
    response = client.post(URL, {"value": "abc", "from_unit": "m", "to_unit": "cm"}, headers=HTMX)
    assert b"Value: Enter a number." in response.content


def test_nan_value_is_rejected(client):
    response = client.post(URL, {"value": "NaN", "from_unit": "m", "to_unit": "cm"}, headers=HTMX)
    assert b"Value: Enter a number." in response.content
