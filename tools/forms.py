"""Builds a Django form from a tool's declared inputs, so no tool needs its own form."""

from django import forms
from django.urls import reverse


def build_form(tool, data=None, initial=None):
    """Bound form when `data` is given (a POST); otherwise an unbound form pre-filled from
    `initial`. Either way, defaults and "choice" options are computed from the current values."""
    supplied = dict((data or initial or {}).items())
    values = {}
    for spec in tool.inputs:  # in order, so a default can depend on earlier inputs
        values[spec.name] = supplied.get(spec.name, _default(spec, values))
    fields = {}
    for spec in tool.inputs:
        if spec.shown_if is None or spec.shown_if(values):
            fields[spec.name] = _field(tool, spec, values)
            fields[spec.name].wide = spec.wide  # read by the template for layout
    return type("ToolForm", (forms.Form,), fields)(data)


def _default(spec, values):
    return spec.default(values) if callable(spec.default) else spec.default


def _field(tool, spec, values):
    attrs = {"class": "form-control"}
    initial = values[spec.name]
    if spec.updates_form:
        # Re-render the form's fields from the current values whenever this input changes.
        attrs.update({
            "hx-get": reverse("tool_detail", args=[tool.slug]),
            "hx-trigger": "change",
            "hx-include": "closest form",
            "hx-target": "#tool-fields",
            "hx-swap": "outerHTML",
        })
    common = {"label": spec.label, "help_text": spec.help, "required": spec.required}

    if spec.kind == "number":
        # Decimal keeps the digits exactly as typed.
        return forms.DecimalField(initial=initial, widget=forms.NumberInput(attrs), **common)

    options = spec.options(values) if spec.kind == "choice" else None
    if options is None:
        return forms.CharField(initial=initial, widget=forms.TextInput(attrs), **common)

    attrs["class"] = "form-select"
    valid = [value for value, _label in options]
    if initial not in valid:
        # e.g. the category changed: use this input's default for the new options.
        initial = _default(spec, values)
        if initial not in valid and valid:
            initial = valid[0]
    return forms.ChoiceField(choices=options, initial=initial, widget=forms.Select(attrs), **common)
