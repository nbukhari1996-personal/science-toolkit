from tools.base import ToolInputError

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
    response = client.post(
        URL, {"value": "12", "category": "length", "from_unit": "inch", "to_unit": "centimeter"},
        headers=HTMX,
    )
    html = response.content.decode()
    assert response.status_code == 200
    assert "30.48 cm" in html
    assert r"\text{centimeter} = \text{inch} \times 2.54" in html
    assert "<html" not in html  # partial only


def test_plain_post_renders_full_page(client):
    response = client.post(URL, {"value": "12", "category": "length", "from_unit": "inch", "to_unit": "centimeter"})
    html = response.content.decode()
    assert "<html" in html and "30.48 cm" in html


def test_incompatible_units_show_error(client):
    response = client.post(
        URL, {"value": "1", "category": "advanced", "from_unit": "m", "to_unit": "s"},
        headers=HTMX,
    )
    html = response.content.decode()
    assert "Can&#x27;t convert" in html
    assert "nan" not in html.lower()


def test_non_numeric_value_shows_error(client):
    response = client.post(
        URL, {"value": "abc", "category": "length", "from_unit": "meter", "to_unit": "centimeter"},
        headers=HTMX,
    )
    assert b"Value: Enter a number." in response.content


def test_nan_value_is_rejected(client):
    response = client.post(
        URL, {"value": "NaN", "category": "length", "from_unit": "meter", "to_unit": "centimeter"},
        headers=HTMX,
    )
    assert b"Value: Enter a number." in response.content


def test_tool_page_renders_unit_dropdowns(client):
    html = client.get(URL).content.decode()
    assert '<select name="from_unit"' in html
    assert '<option value="meter" selected>meter (m)</option>' in html


def test_category_change_returns_only_fields_for_new_category(client):
    params = {"value": "3", "category": "mass", "from_unit": "inch", "to_unit": "centimeter"}
    html = client.get(URL, params, headers=HTMX).content.decode()
    assert html.lstrip().startswith('<div id="tool-fields"')
    assert "kilogram (kg)" in html
    assert "inch (in)" not in html
    assert 'value="3"' in html
    assert '<div id="result" hx-swap-oob="true"></div>' in html  # clears the stale result


def test_advanced_category_returns_text_inputs(client):
    params = {"category": "advanced", "from_unit": "inch", "to_unit": "centimeter"}
    html = client.get(URL, params, headers=HTMX).content.decode()
    assert 'type="text" name="from_unit" value="inch"' in html


def test_advanced_post_converts_any_pint_unit(client):
    data = {"value": "-10", "category": "advanced", "from_unit": "delta_degC", "to_unit": "delta_degF"}
    response = client.post(URL, data, headers=HTMX)
    assert "-18 Δ°F" in response.content.decode()


def test_unit_outside_category_shows_error(client):
    data = {"value": "1", "category": "mass", "from_unit": "inch", "to_unit": "kilogram"}
    html = client.post(URL, data, headers=HTMX).content.decode()
    assert "alert-danger" in html and "From:" in html


MATH_URL = "/tools/math-engine/"


def test_index_lists_math_engine(client):
    assert b"Math engine" in client.get("/").content


def test_operation_change_shows_bounds(client):
    html = client.get(MATH_URL, {"operation": "integrate"}, headers=HTMX).content.decode()
    assert 'name="lower"' in html and 'name="upper"' in html


def test_math_result_renders_latex_approximation_and_plot(client):
    data = {"expression": "e^(-x^2)", "operation": "integrate", "variable": "x",
            "lower": "-oo", "upper": "oo"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert r"\(\displaystyle \sqrt{\pi}\)" in html
    assert "≈ 1.77245" in html
    assert 'id="plot-data"' in html and "plotly" in html


def test_no_plot_markup_without_plot(client):
    data = {"value": "1", "category": "length", "from_unit": "meter", "to_unit": "kilometer"}
    html = client.post(URL, data, headers=HTMX).content.decode()
    assert "plot-data" not in html and "plotly" not in html


def test_math_input_error_is_shown(client):
    data = {"expression": "x^2 + 1 = 0", "operation": "solve", "variable": "x"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert "alert-danger" in html and "No real solutions" in html


def test_views_compute_in_the_worker(client, monkeypatch):
    from tools import worker

    def too_slow(tool, values):
        raise ToolInputError("This took longer than 5 s and was stopped.")

    monkeypatch.setattr(worker, "compute", too_slow)
    data = {"expression": "x", "operation": "simplify", "variable": "x"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert "alert-danger" in html and "longer than 5 s" in html
