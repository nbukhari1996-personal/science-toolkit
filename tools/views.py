from urllib.parse import urlencode

from django.http import Http404
from django.shortcuts import render
from django.urls import reverse

from tools import registry, router, worker
from tools.base import ToolInputError
from tools.categories import CATEGORIES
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
    context = {"categories": categories, "examples": router.examples(), "query": query,
               "mode": mode, **answer(query, mode)}
    return render(request, "tools/home.html", context)


def ask(request):
    """The answer to a homepage query, for HTMX to swap in."""
    context = answer(request.GET.get("q", ""), request.GET.get("mode", "text"))
    return render(request, "tools/_answer.html", context)


def answer(query, mode):
    if not query.strip():
        return {}
    route = router.route(query, mode)
    if route is None:
        return {"unrecognised": True, "examples": router.examples()}
    tool = registry.get(route.tool)
    context = {
        "route": route,
        "tool": tool,
        "open_url": reverse("tool_detail", args=[tool.slug]) + "?"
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
