"""Translate Odoo field definitions (from ``fields_get``) into display and input.

These are deliberately *pure* functions (no UI imports): they categorize a
field, format a value for display, and parse text input back into a value that
can be written to Odoo. The screen layer builds the widgets on top of this.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

# Logical categories into which we group Odoo field types.
KIND_CHAR = "char"
KIND_TEXT = "text"
KIND_INT = "int"
KIND_FLOAT = "float"
KIND_BOOL = "bool"
KIND_SELECTION = "selection"
KIND_DATE = "date"
KIND_DATETIME = "datetime"
KIND_MANY2ONE = "many2one"
KIND_X2MANY = "x2many"
KIND_BINARY = "binary"
KIND_OTHER = "other"

_TYPE_TO_KIND = {
    "char": KIND_CHAR,
    "html": KIND_TEXT,
    "text": KIND_TEXT,
    "integer": KIND_INT,
    "float": KIND_FLOAT,
    "monetary": KIND_FLOAT,
    "boolean": KIND_BOOL,
    "selection": KIND_SELECTION,
    "date": KIND_DATE,
    "datetime": KIND_DATETIME,
    "many2one": KIND_MANY2ONE,
    "one2many": KIND_X2MANY,
    "many2many": KIND_X2MANY,
    "binary": KIND_BINARY,
}

#: Categories we are allowed to edit in v1.
EDITABLE_KINDS = frozenset({
    KIND_CHAR, KIND_TEXT, KIND_INT, KIND_FLOAT, KIND_BOOL,
    KIND_SELECTION, KIND_DATE, KIND_DATETIME, KIND_MANY2ONE,
})

_DATE_FMT = "%Y-%m-%d"
_DATETIME_FMT = "%Y-%m-%d %H:%M:%S"


def field_kind(fdef: dict) -> str:
    """Return the logical category of a field."""
    return _TYPE_TO_KIND.get(fdef.get("type"), KIND_OTHER)


def is_editable(fdef: dict) -> bool:
    """Whether a field is editable in v1 (not readonly and a supported type)."""
    if fdef.get("readonly"):
        return False
    return field_kind(fdef) in EDITABLE_KINDS


def _selection_label(fdef: dict, key: Any) -> str:
    for opt_key, opt_label in fdef.get("selection") or []:
        if opt_key == key:
            return opt_label
    return str(key)


def format_value(fdef: dict, value: Any) -> str:
    """Format a value for display in a list or form."""
    kind = field_kind(fdef)
    if kind == KIND_BOOL:
        return "✓" if value else "✗"
    if value is False or value is None:
        return ""
    if kind == KIND_MANY2ONE:
        # Odoo returns [id, name].
        return value[1] if isinstance(value, (list, tuple)) and len(value) == 2 else str(value)
    if kind == KIND_X2MANY:
        return f"{len(value)} record(s)" if value else ""
    if kind == KIND_SELECTION:
        return _selection_label(fdef, value)
    if kind == KIND_BINARY:
        return "(binary)"
    return str(value)


def parse_input(fdef: dict, text: str) -> Any:
    """Parse text input into a value writable to Odoo.

    Empty text becomes ``False`` (clear the field). Invalid input raises a
    ``ValueError`` with a readable message.
    """
    kind = field_kind(fdef)
    text = text.strip()
    if text == "":
        return False
    if kind in (KIND_CHAR, KIND_TEXT):
        return text
    if kind == KIND_INT:
        try:
            return int(text)
        except ValueError:
            raise ValueError("Whole number expected.") from None
    if kind == KIND_FLOAT:
        try:
            return float(text)
        except ValueError:
            raise ValueError("Number expected.") from None
    if kind == KIND_SELECTION:
        keys = [str(k) for k, _ in fdef.get("selection") or []]
        if text not in keys:
            raise ValueError(f"Choose one of: {', '.join(keys)}.")
        return text
    if kind == KIND_DATE:
        try:
            datetime.strptime(text, _DATE_FMT)
        except ValueError:
            raise ValueError("Date expected in format YYYY-MM-DD.") from None
        return text
    if kind == KIND_DATETIME:
        try:
            datetime.strptime(text, _DATETIME_FMT)
        except ValueError:
            raise ValueError("Date/time expected: YYYY-MM-DD HH:MM:SS.") from None
        return text
    # many2one/other are not parsed via free text.
    return text


def input_text(fdef: dict, value: Any) -> str:
    """The text that should go into an Input widget for an existing value."""
    kind = field_kind(fdef)
    if value is False or value is None:
        return ""
    if kind == KIND_MANY2ONE:
        return value[1] if isinstance(value, (list, tuple)) and len(value) == 2 else str(value)
    if kind == KIND_SELECTION:
        return str(value)
    return str(value)


def many2one_id(value: Any) -> int | bool:
    """Extract the id from a many2one value ([id, name]) or return False."""
    if isinstance(value, (list, tuple)) and value:
        return int(value[0])
    return False


# Kinds we show as a column in the record list (compact, scalar values).
_LIST_KINDS = frozenset({
    KIND_CHAR, KIND_INT, KIND_FLOAT, KIND_BOOL,
    KIND_SELECTION, KIND_DATE, KIND_DATETIME, KIND_MANY2ONE,
})


def list_columns(fields_def: dict[str, dict], max_columns: int = 6) -> list[str]:
    """Pick suitable columns for the record list.

    ``display_name`` always comes first; after that, scalar fields are added in
    the order of ``fields_get`` until ``max_columns`` is reached.
    """
    columns: list[str] = ["display_name"]
    for fname, fdef in fields_def.items():
        if len(columns) >= max_columns:
            break
        if fname == "id" or fname in columns or fname.startswith("__"):
            continue
        if field_kind(fdef) in _LIST_KINDS:
            columns.append(fname)
    return columns
