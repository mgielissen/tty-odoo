import pytest

from tty_odoo import fields


def f(type_, **extra):
    return {"type": type_, "string": "X", **extra}


def test_field_kind_mapping():
    assert fields.field_kind(f("char")) == fields.KIND_CHAR
    assert fields.field_kind(f("monetary")) == fields.KIND_FLOAT
    assert fields.field_kind(f("one2many")) == fields.KIND_X2MANY
    assert fields.field_kind(f("weirdtype")) == fields.KIND_OTHER


def test_is_editable_respects_readonly_and_kind():
    assert fields.is_editable(f("char"))
    assert not fields.is_editable(f("char", readonly=True))
    assert not fields.is_editable(f("one2many"))  # x2many = readonly in v1
    assert not fields.is_editable(f("binary"))


def test_format_bool():
    assert fields.format_value(f("boolean"), True) == "✓"
    assert fields.format_value(f("boolean"), False) == "✗"


def test_format_many2one_and_empty():
    assert fields.format_value(f("many2one"), [4, "Acme"]) == "Acme"
    assert fields.format_value(f("many2one"), False) == ""


def test_format_x2many_and_selection():
    assert fields.format_value(f("many2many"), [1, 2, 3]) == "3 record(s)"
    sel = f("selection", selection=[["draft", "Concept"], ["done", "Klaar"]])
    assert fields.format_value(sel, "done") == "Klaar"


def test_parse_empty_clears_to_false():
    assert fields.parse_input(f("char"), "  ") is False


def test_parse_int_and_float():
    assert fields.parse_input(f("integer"), "42") == 42
    assert fields.parse_input(f("float"), "3.14") == 3.14
    with pytest.raises(ValueError):
        fields.parse_input(f("integer"), "x")


def test_parse_selection_validates():
    sel = f("selection", selection=[["a", "A"], ["b", "B"]])
    assert fields.parse_input(sel, "a") == "a"
    with pytest.raises(ValueError):
        fields.parse_input(sel, "z")


def test_parse_date_validates_format():
    assert fields.parse_input(f("date"), "2026-06-16") == "2026-06-16"
    with pytest.raises(ValueError):
        fields.parse_input(f("date"), "16-06-2026")


def test_parse_datetime_validates_format():
    assert fields.parse_input(f("datetime"), "2026-06-16 10:30:00") == "2026-06-16 10:30:00"
    with pytest.raises(ValueError):
        fields.parse_input(f("datetime"), "2026-06-16")


def test_input_text_for_many2one():
    assert fields.input_text(f("many2one"), [9, "Beta"]) == "Beta"
    assert fields.input_text(f("char"), False) == ""


def test_many2one_id():
    assert fields.many2one_id([7, "X"]) == 7
    assert fields.many2one_id(False) is False


def test_list_columns_prepends_display_name_and_limits():
    fdefs = {
        "display_name": f("char"),
        "name": f("char"),
        "active": f("boolean"),
        "parent_id": f("many2one"),
        "comment": f("text"),       # text is not chosen as a column
        "child_ids": f("one2many"),  # x2many neither
        "email": f("char"),
        "phone": f("char"),
        "ref": f("char"),
    }
    cols = fields.list_columns(fdefs, max_columns=4)
    assert cols[0] == "display_name"
    assert "comment" not in cols and "child_ids" not in cols
    assert len(cols) == 4
