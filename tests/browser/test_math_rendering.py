"""LaTeX in results must render with KaTeX, including results HTMX swaps into the page.

These run the real page in Chrome; they're skipped if Playwright or Chrome isn't installed.
"""

import os

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

# Playwright's sync API runs an event loop in this thread; Django's live server and test
# database teardown are synchronous and safe here.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome")
        except Exception as e:  # Chrome not installed
            pytest.skip(f"Chrome not available: {e}")
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    page = browser.new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    yield page
    page.close()


def assert_math_rendered(page, selector):
    page.wait_for_selector(f"{selector} .katex")
    text = page.inner_text(selector)
    for delimiter in (r"\(", r"\)", r"\[", r"\]", "$$"):
        assert delimiter not in text, f"raw {delimiter!r} left in {selector}"


def compute(page):
    page.click("button[type=submit]")
    page.wait_for_selector("#result .answer, #result .alert-danger")


def test_swapped_converter_result_renders_math(live_server, page):
    page.goto(f"{live_server.url}/tools/unit-converter/")
    page.select_option("#id_category", "temperature")  # swaps the fields first
    page.wait_for_selector("#id_from_unit option[value=kelvin]", state="attached")
    compute(page)
    assert_math_rendered(page, "#result")
    assert "273.15" in page.inner_text("#result")
    assert page.errors == []


def test_every_later_swap_renders_math(live_server, page):
    page.goto(f"{live_server.url}/tools/math-engine/")
    page.wait_for_selector("math-field")
    for example in range(3):  # each example fills the editor and runs its operation
        page.locator("[data-example]").nth(example).click()
        page.wait_for_selector("#result .answer, #result .alert-danger")
        assert_math_rendered(page, "#result")
        page.evaluate("document.querySelector('#result').innerHTML = ''")
    assert page.errors == []


def test_full_page_result_without_htmx_renders_math(live_server, page):
    # No-JS-style form post: the server returns the whole page with the result in it.
    page.goto(f"{live_server.url}/tools/unit-converter/")
    page.eval_on_selector("form", "form => form.removeAttribute('hx-post')")
    page.evaluate("htmx.process(document.body)")
    page.click("button[type=submit]")
    page.wait_for_load_state()
    assert_math_rendered(page, "#result")


def test_phone_width_has_no_sideways_scroll(live_server, browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    for path in ("/tools/math-engine/", "/tools/unit-converter/", "/"):
        page.goto(f"{live_server.url}{path}")
        page.wait_for_load_state("networkidle")
        assert page.evaluate("document.documentElement.scrollWidth") <= 390, path
    context.close()


def test_quick_successive_results_load_plotly_once(live_server, page):
    page.goto(f"{live_server.url}/tools/math-engine/")
    page.wait_for_selector("math-field")
    page.locator("[data-example]").nth(0).click()  # a result with a plot...
    page.wait_for_selector("#result .answer")
    page.locator("[data-example]").nth(1).click()  # ...replaced before Plotly has loaded
    page.wait_for_function("document.querySelector('#result .result-plot.js-plotly-plot .main-svg')")
    assert page.evaluate("document.querySelectorAll('script[src*=plotly]').length") == 1
    tops = page.evaluate("[...document.querySelectorAll('#result .result-plot .main-svg')]"
                         ".map(svg => Math.round(svg.getBoundingClientRect().top))")
    assert len(set(tops)) == 1  # the plot's layers sit on top of each other, not stacked
    assert page.errors == []


def test_plot_layout_survives_a_second_result(live_server, page):
    # htmx briefly gives a swapped-in element with a reused id the old element's attributes;
    # a plot drawn in that moment lost Plotly's class afterwards and its layers came apart.
    page.goto(f"{live_server.url}/tools/math-engine/")
    page.wait_for_selector("math-field")
    page.locator("[data-example]").nth(0).click()
    page.wait_for_selector("#result .js-plotly-plot .main-svg")  # Plotly loaded and drawn
    page.locator("[data-example]").nth(1).click()
    page.wait_for_function("document.querySelector('#result .answer')?.textContent.includes('sin')")
    page.wait_for_timeout(300)  # past htmx's settle delay
    plot = "#result .result-plot"
    assert "js-plotly-plot" in page.get_attribute(plot, "class")
    tops = page.evaluate(f"[...document.querySelectorAll('{plot} .main-svg')]"
                         ".map(svg => Math.round(svg.getBoundingClientRect().top))")
    assert len(tops) > 1 and len(set(tops)) == 1
    assert page.errors == []
