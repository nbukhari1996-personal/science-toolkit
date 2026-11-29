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


def test_math_page_has_editor_buttons_and_examples(client):
    html = client.get(MATH_URL).content.decode()
    assert 'data-math-input' in html and "mathlive@0.111.4/mathlive.min.js" in html
    assert 'name="operation" value="solve"' in html and 'data-choice="solve"' in html
    assert "data-example=" in html and r"\sum_{n=1}^{\infty}" in html
    assert ">Compute</button>" not in html  # the operation buttons submit


def test_pages_without_math_skip_mathlive(client):
    html = client.get(URL).content.decode()
    assert "mathlive" not in html and ">Compute</button>" in html


def test_preview_shows_interpretation_and_suggestion(client):
    html = client.get(MATH_URL, {"preview": "1", "expression": r"x^{2}-4=0"}, headers=HTMX)
    html = html.content.decode()
    assert "Interpreted as" in html and r"x^{2} - 4 = 0" in html
    assert 'data-suggested="solve"' in html


def test_preview_error_points_to_the_problem(client):
    html = client.get(MATH_URL, {"preview": "1", "expression": "x++1"}, headers=HTMX).content.decode()
    assert "Two operators in a row" in html and r"\boxed{+}" in html
    assert 'data-suggested=""' in html


def test_preview_targets_itself_not_the_result(client):
    # the form's hx-target="#result" is inherited; the preview must override it
    html = client.get(MATH_URL).content.decode()
    preview = html[html.index('id="preview"'):]
    assert 'hx-target="this"' in preview[:preview.index(">")]


def test_empty_preview(client):
    html = client.get(MATH_URL, {"preview": "1", "expression": ""}, headers=HTMX).content.decode()
    assert "Interpreted" not in html and 'data-suggested=""' in html


def test_math_result_renders_latex_approximation_and_plot(client):
    data = {"expression": r"\int_{-\infty}^{\infty}e^{-x^{2}}\,\mathrm{d}x", "operation": "evaluate"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert r"\(\displaystyle \sqrt{\pi}\)" in html
    assert "≈ 1.77245" in html
    assert 'id="plot-data"' in html and "plotly" in html


def test_math_error_shows_highlighted_input(client):
    data = {"expression": r"\frac{1}{\placeholder{}}", "operation": "evaluate"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert "Fill in the empty box" in html and r"\boxed{\;?\;}" in html


def test_no_plot_markup_without_plot(client):
    data = {"value": "1", "category": "length", "from_unit": "meter", "to_unit": "kilometer"}
    html = client.post(URL, data, headers=HTMX).content.decode()
    assert "plot-data" not in html and "plotly" not in html


def test_math_input_error_is_shown(client):
    data = {"expression": "x^2 + 1 = 0", "operation": "solve"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert "alert-danger" in html and "No real solutions" in html


def test_views_compute_in_the_worker(client, monkeypatch):
    from tools import worker

    def too_slow(tool, values):
        raise ToolInputError("This took longer than 5 s and was stopped.")

    monkeypatch.setattr(worker, "compute", too_slow)
    data = {"expression": "x", "operation": "simplify"}
    html = client.post(MATH_URL, data, headers=HTMX).content.decode()
    assert "alert-danger" in html and "longer than 5 s" in html


def test_no_template_comment_leaks_into_pages(client):
    for url in (URL, MATH_URL, "/"):
        html = client.get(url).content.decode()
        # a leaked {# ... #} ends in "#}"; "{#" alone appears in MathLive templates like {#?}
        assert "#}" not in html and "comment %}" not in html, url


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200 and response.content == b"ok"
