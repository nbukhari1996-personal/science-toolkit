"""Builds a Django form from a tool's declared inputs, so no tool needs its own form."""

from django import forms

FIELD_TYPES = {
    "number": forms.DecimalField,  # Decimal keeps the digits exactly as typed
    "unit": forms.CharField,
}


def build_form(tool, data=None):
    fields = {
        i.name: FIELD_TYPES[i.kind](
            label=i.label,
            initial=i.default,
            help_text=i.help,
            widget=FIELD_TYPES[i.kind].widget(attrs={"class": "form-control"}),
        )
        for i in tool.inputs
    }
    return type("ToolForm", (forms.Form,), fields)(data)
