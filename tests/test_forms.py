from django import forms

from tools import registry
from tools.forms import build_form

converter = registry.get("unit-converter")


def test_default_form_lists_length_units():
    form = build_form(converter)
    choices = dict(form.fields["from_unit"].choices)
    assert choices["inch"] == "inch (in)"
    assert "kilogram" not in choices
    assert form.fields["category"].initial == "length"
    assert form.fields["from_unit"].initial == "meter"
    assert form.fields["to_unit"].initial == "kilometer"


def test_category_change_falls_back_to_defaults_of_new_category():
    initial = {"value": "5", "category": "mass", "from_unit": "inch", "to_unit": "centimeter"}
    form = build_form(converter, initial=initial)
    assert form.fields["from_unit"].initial == "kilogram"
    assert form.fields["to_unit"].initial == "gram"  # differs from "from"
    assert form.fields["value"].initial == "5"
    assert "inch" not in dict(form.fields["from_unit"].choices)


def test_units_still_valid_in_new_category_are_kept():
    initial = {"category": "length", "from_unit": "mile", "to_unit": "foot"}
    form = build_form(converter, initial=initial)
    assert (form.fields["from_unit"].initial, form.fields["to_unit"].initial) == ("mile", "foot")


def test_advanced_category_gives_free_text_prefilled_with_previous_unit():
    form = build_form(converter, initial={"category": "advanced", "from_unit": "inch"})
    assert isinstance(form.fields["from_unit"], forms.CharField)
    assert not isinstance(form.fields["from_unit"], forms.ChoiceField)
    assert form.fields["from_unit"].initial == "inch"


def test_unit_outside_selected_category_is_rejected():
    data = {"value": "1", "category": "mass", "from_unit": "inch", "to_unit": "kilogram"}
    form = build_form(converter, data)
    assert not form.is_valid()
    assert "from_unit" in form.errors


def test_category_select_triggers_htmx_refresh():
    attrs = build_form(converter).fields["category"].widget.attrs
    assert attrs["hx-get"] == "/tools/unit-converter/"
    assert attrs["hx-target"] == "#tool-fields"
    assert "hx-get" not in build_form(converter).fields["from_unit"].widget.attrs


math_engine = registry.get("math-engine")


def test_fields_shown_only_for_their_operation():
    assert set(build_form(math_engine).fields) == {"expression", "operation", "variable"}
    integrate = build_form(math_engine, initial={"operation": "integrate"})
    assert {"lower", "upper"} <= set(integrate.fields) and "point" not in integrate.fields
    limit = build_form(math_engine, initial={"operation": "limit"})
    assert "point" in limit.fields and "lower" not in limit.fields


def test_optional_bounds_may_be_blank():
    data = {"expression": "x", "operation": "integrate", "variable": "x", "lower": "", "upper": ""}
    form = build_form(math_engine, data)
    assert form.is_valid(), form.errors
