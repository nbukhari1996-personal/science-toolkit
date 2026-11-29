from urllib.parse import urlencode

from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from scipy.constants import physical_constants

from tools import registry, router, worker
from tools.base import ToolInputError
from tools.categories import CATEGORIES
from tools.constants import catalogue
from tools.constants.physical_constants import unit_latex, value_latex
from tools.forms import build_form
from tools.resources import RESOURCES


def index(request):
    """Homepage: the query box (with its answer, for /?q=...) and the subject categories."""
    query, mode = request.GET.get("q", ""), request.GET.get("mode", "text")
    tools = registry.all_by_domain()
    categories = [
        {"category": c, "resources": RESOURCES.get(c.slug, []),
         "tools": [t for domain in c.domains for t in tools.get(domain, [])]}
        for c in CATEGORIES
    ]
    found = answer(query, mode)
    if "redirect" in found:
        return redirect(found["redirect"])
    context = {"categories": categories, "examples": router.examples(), "query": query,
               "mode": mode, **found}
    return render(request, "tools/home.html", context)


def ask(request):
    """The answer to a homepage query, for HTMX to swap in."""
    context = answer(request.GET.get("q", ""), request.GET.get("mode", "text"))
    if "redirect" in context:
        return HttpResponse(headers={"HX-Redirect": context["redirect"]})  # htmx navigates there
    return render(request, "tools/_answer.html", context)


def answer(query, mode):
    if not query.strip():
        return {}
    route = router.route(query, mode)
    if route is None:
        return {"unrecognised": True, "examples": router.examples()}
    if route.redirect:
        return {"redirect": route.redirect}
    tool = registry.get(route.tool)
    context = {
        "route": route,
        "tool": tool,
        "open_url": tool.url() + "?"
                    + urlencode({name: str(value) for name, value in route.values.items()}),
    }
    try:
        context["result"] = worker.compute(tool, route.values)
    except ToolInputError as e:
        context["errors"], context["error_highlight"] = [str(e)], e.highlight
    return context


def tool_detail(request, slug):
    try:
        tool = registry.get(slug)
    except KeyError:
        raise Http404(f"No tool named {slug!r}")

    context = {"tool": tool}
    if request.method == "GET" and not request.headers.get("HX-Request") and tool.url() != request.path:
        return redirect(tool.url())  # the tool has its own page
    if request.method != "POST":
        if request.headers.get("HX-Request") and "preview" in request.GET and tool.has_preview:
            try:
                context["preview"] = worker.call(tool.preview, request.GET.dict())
            except ToolInputError as e:
                context["errors"], context["error_highlight"] = [str(e)], e.highlight
            return render(request, "tools/_preview.html", context)
        if request.headers.get("HX-Request"):
            # An input with updates_form changed: re-render the fields from current values.
            context["form"] = build_form(tool, initial=request.GET.dict())
            return render(request, "tools/_fields_refresh.html", context)
        # values in the URL (e.g. "Open in ..." from the homepage) prefill the form
        context["form"] = build_form(tool, initial=request.GET.dict() or None)
        return render(request, "tools/tool_detail.html", context)

    form = build_form(tool, request.POST)
    context["form"] = form
    if form.is_valid():
        try:
            context["result"] = worker.compute(tool, form.cleaned_data)
        except ToolInputError as e:
            context["errors"], context["error_highlight"] = [str(e)], e.highlight
    else:
        context["errors"] = [
            f"{form.fields[name].label}: {msg}" for name, msgs in form.errors.items() for msg in msgs
        ]

    # HTMX swaps in just the result; without JS, re-render the whole page.
    template = "tools/_result.html" if request.headers.get("HX-Request") else "tools/tool_detail.html"
    return render(request, template, context)


def constants_table(request, slug=None):
    """Reference table of physical constants; /constants/<slug>/ highlights that row."""
    if slug is not None and catalogue.by_slug(slug) is None:
        raise Http404(f"No constant named {slug!r}")
    sections = []
    for section_id, title, entries in catalogue.SECTIONS:
        rows = []
        for entry in entries:
            value, unit, uncertainty = physical_constants[entry.key]
            rows.append({
                "entry": entry,
                "value": value_latex(value, uncertainty),
                "unit": unit_latex(unit),
                "exact": uncertainty == 0,
                "copy": repr(value).removesuffix(".0"),
                "search": " ".join((entry.name, entry.search, title, entry.key)).lower(),
            })
        sections.append({"id": section_id, "title": title, "rows": rows})
    context = {"sections": sections, "target": slug, "tool": registry.get("physical-constants"),
               "filter": request.GET.get("name", "")}
    return render(request, "tools/constants.html", context)
