from django.http import Http404
from django.shortcuts import render

from tools import registry, worker
from tools.base import ToolInputError
from tools.forms import build_form


def index(request):
    return render(request, "tools/index.html", {"domains": registry.all_by_domain()})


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
        context["form"] = build_form(tool)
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
