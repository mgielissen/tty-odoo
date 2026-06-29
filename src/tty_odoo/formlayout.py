"""Convert a parsed form-arch into a render model (pure functions).

The model keeps the arch nodes so the render layer can evaluate the per-field
modifiers (``invisible``/``readonly``) against the current record. The
structure (groups → columns, notebook → pages, embedded one2many) is computed
here once.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dfield

from . import arch
from . import fields as fld

# Presentation tags we flatten (children promoted up), except smart-button boxes.
_TRANSPARENT = {"sheet", "div", "span", "data"}


@dataclass
class Field:
    node: arch.Node
    name: str
    label: str
    meta: dict
    inv: list = dfield(default_factory=list)  # invisible exprs of enclosing containers


@dataclass
class Grid:
    columns: list[list[Field]]


@dataclass
class Section:
    title: str


@dataclass
class Embedded:
    node: arch.Node
    name: str
    label: str
    meta: dict
    inv: list = dfield(default_factory=list)


@dataclass
class Notebook:
    pages: list["Page"]


@dataclass
class Page:
    title: str
    items: list = dfield(default_factory=list)


@dataclass
class FormModel:
    title: str
    header_buttons: list[dict]
    statusbar: str | None
    items: list = dfield(default_factory=list)


def _is_button_box(node: arch.Node) -> bool:
    return "oe_button_box" in str(node.get("class", "")) or node.get("name") == "button_box"


def _label_for(node: arch.Node, meta: dict) -> str:
    return node.get("string") or meta.get("string") or node.get("name") or "?"


def _static_invisible(node: arch.Node) -> bool:
    return str(node.get("invisible", "")).strip() in ("1", "True")


def _push_inv(inherited: list, node: arch.Node) -> list:
    """Return the inherited invisible exprs + those of ``node`` (if dynamic)."""
    expr = node.get("invisible")
    if expr and not _static_invisible(node):
        return inherited + [expr]
    return inherited


def _fields_in(container: arch.Node, fields_meta: dict, inherited: list) -> list[Field]:
    """Collect fields within a group (flattened through transparent tags)."""
    out: list[Field] = []
    for child in container.children:
        if child.tag == "field":
            name = child.get("name")
            if not name or child.get("widget") == "statusbar":
                continue
            if _static_invisible(child):
                continue
            meta = fields_meta.get(name, {})
            out.append(Field(child, name, _label_for(child, meta), meta, list(inherited)))
        elif child.tag in _TRANSPARENT and not _is_button_box(child):
            if _static_invisible(child):
                continue
            out.extend(_fields_in(child, fields_meta, _push_inv(inherited, child)))
    return out


def _grid_from_group(group: arch.Node, fields_meta: dict, inherited: list) -> Grid:
    inh = _push_inv(inherited, group)
    child_groups = [c for c in group.children if c.tag == "group"]
    if child_groups:
        columns = [_fields_in(g, fields_meta, _push_inv(inh, g)) for g in child_groups]
    else:
        columns = [_fields_in(group, fields_meta, inh)]
    return Grid([c for c in columns if c])


def _walk(container: arch.Node, fields_meta: dict, inherited: list | None = None) -> list:
    inherited = inherited or []
    items: list = []
    for child in container.children:
        if child.tag == "header":
            continue
        if _is_button_box(child) or _static_invisible(child):
            continue
        if child.tag in _TRANSPARENT:
            items.extend(_walk(child, fields_meta, _push_inv(inherited, child)))
        elif child.tag == "group":
            grid = _grid_from_group(child, fields_meta, inherited)
            if grid.columns:
                items.append(grid)
        elif child.tag == "notebook":
            pages = []
            for page in child.findall("page"):
                if _static_invisible(page):
                    continue
                pages.append(Page(page.get("string") or "",
                                  _walk(page, fields_meta, _push_inv(inherited, page))))
            if pages:
                items.append(Notebook(pages))
        elif child.tag == "separator":
            if child.get("string"):
                items.append(Section(child.get("string")))
        elif child.tag == "field":
            name = child.get("name")
            if not name or child.get("widget") == "statusbar":
                continue
            meta = fields_meta.get(name, {})
            if fld.field_kind(meta) == fld.KIND_X2MANY:
                items.append(Embedded(child, name, _label_for(child, meta), meta, list(inherited)))
            else:
                items.append(Grid([[Field(child, name, _label_for(child, meta), meta, list(inherited))]]))
    return items


def _header_buttons(root: arch.Node) -> list[dict]:
    buttons: list[dict] = []
    for header in root.findall("header"):
        for btn in header.findall("button"):
            if not btn.get("string"):
                continue
            buttons.append({
                "name": btn.get("name"),
                "string": btn.get("string"),
                "type": btn.get("type", "object"),
                "invisible": btn.get("invisible"),
                "confirm": btn.get("confirm"),
            })
    return buttons


def _find_statusbar(root: arch.Node) -> str | None:
    for node in root.iter():
        if node.tag == "field" and node.get("widget") == "statusbar":
            return node.get("name")
    return None


def build(arch_root: arch.Node, fields_meta: dict, model: str = "") -> FormModel:
    """Build a :class:`FormModel` from a parsed form-arch."""
    title = arch_root.get("string") or model
    return FormModel(
        title=title,
        header_buttons=_header_buttons(arch_root),
        statusbar=_find_statusbar(arch_root),
        items=_walk(arch_root, fields_meta),
    )
