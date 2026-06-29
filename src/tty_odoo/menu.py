"""Build the Odoo menu tree from flat ``ir.ui.menu`` rows.

The TUI shows the menu in two columns (like the old openerp-text): the top-level
categories on the left, the (nested) submenus of the selected category on the right.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MenuItem:
    """A single menu item; ``action`` is a reference ('ir.actions.act_window,42') or False."""

    id: int
    name: str
    action: object = False
    children: list["MenuItem"] = field(default_factory=list)

    @property
    def has_action(self) -> bool:
        return bool(self.action)


def build_tree(rows: list[dict]) -> list[MenuItem]:
    """Convert ``search_read`` rows into a nested list of top-level :class:`MenuItem`.

    Expects fields ``id``, ``name``, ``parent_id`` ([id, name] or False) and
    ``action``. The order of ``rows`` (by sequence) is preserved.
    """
    by_id: dict[int, MenuItem] = {}
    for row in rows:
        by_id[row["id"]] = MenuItem(row["id"], row.get("name") or "", row.get("action") or False)

    roots: list[MenuItem] = []
    for row in rows:
        item = by_id[row["id"]]
        parent = row.get("parent_id")
        parent_id = parent[0] if isinstance(parent, (list, tuple)) else False
        if not parent_id:
            roots.append(item)
        elif parent_id in by_id:
            by_id[parent_id].children.append(item)
        # else: orphan (parent is filtered/invisible) -> drop it, just like the webclient.
    return roots


def flatten(items: list[MenuItem], depth: int = 0) -> list[tuple[MenuItem, int]]:
    """Flatten a (sub)tree into ``(item, depth)`` pairs for display."""
    out: list[tuple[MenuItem, int]] = []
    for item in items:
        out.append((item, depth))
        out.extend(flatten(item.children, depth + 1))
    return out
