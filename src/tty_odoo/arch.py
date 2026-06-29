"""Parse Odoo view arch (XML) into a simple node tree.

The tree is deliberately generic: the render layer assigns meaning to tags
(``form``, ``group``, ``notebook``, ``page``, ``field``, ``button`` …) and
treats presentation tags (``sheet``, ``div``, ``span`` …) as transparent.

XML entities (``&lt;`` etc.) are decoded by the parser, so modifier
expressions come out as plain Python text (``state < 0``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator
from xml.etree import ElementTree as ET

#: Tags that act as transparent containers in a form: their children bubble
#: up, the tag itself has no rendering of its own.
TRANSPARENT_TAGS = frozenset({"sheet", "div", "span", "data", "form_view"})


@dataclass
class Node:
    """A single element from the arch."""

    tag: str
    attrs: dict
    children: list["Node"] = field(default_factory=list)
    text: str = ""

    def get(self, key: str, default=None):
        return self.attrs.get(key, default)

    def findall(self, tag: str) -> list["Node"]:
        return [c for c in self.children if c.tag == tag]

    def iter(self) -> Iterator["Node"]:
        yield self
        for child in self.children:
            yield from child.iter()

    def iter_fields(self) -> Iterator["Node"]:
        for node in self.iter():
            if node.tag == "field":
                yield node


def parse(arch_xml: str) -> Node:
    """Parse an arch string into a :class:`Node` tree."""
    root = ET.fromstring(arch_xml)
    return _convert(root)


def _convert(element: ET.Element) -> Node:
    return Node(
        tag=element.tag,
        attrs=dict(element.attrib),
        children=[_convert(child) for child in element],
        text=(element.text or "").strip(),
    )


def list_columns(root: Node, fields_meta: dict) -> list[dict]:
    """Determine the visible columns of a ``<list>``/``<tree>`` view.

    Skips ``column_invisible="True"`` and ``optional="hide"``. Each column is
    ``{name, string, widget, type}`` where type comes from ``fields_meta``.
    """
    columns: list[dict] = []
    for node in root.children:
        if node.tag != "field":
            continue
        if str(node.get("column_invisible", "")).strip() in ("True", "1"):
            continue
        if node.get("optional") == "hide":
            continue
        name = node.get("name")
        if not name:
            continue
        meta = fields_meta.get(name, {})
        columns.append({
            "name": name,
            "string": node.get("string") or meta.get("string") or name,
            "widget": node.get("widget"),
            "type": meta.get("type", "char"),
        })
    return columns
