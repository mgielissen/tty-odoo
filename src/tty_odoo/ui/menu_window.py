"""Two-column menu window: categories on the left, submenu tree on the right."""

from __future__ import annotations

import curses

from .. import menu as menumod
from . import draw
from .actions import open_action
from .screen import Window

ENTER_KEYS = (curses.KEY_ENTER, 10, 13)
LEFT_PANE_WIDTH = 28


class MenuWindow(Window):
    title = "Menu"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.roots: list[menumod.MenuItem] = []
        self.loaded = False
        self.left = 0
        self.right = 0
        self.pane = "left"
        self.flat: list[tuple[menumod.MenuItem, int]] = []

    def on_focus(self) -> None:
        if not self.loaded:
            rows = self.app.client.load_menus()
            self.roots = menumod.build_tree(rows)
            self.loaded = True
            self._rebuild_flat()

    def _rebuild_flat(self) -> None:
        if self.roots:
            self.flat = menumod.flatten(self.roots[self.left].children)
        else:
            self.flat = []
        self.right = 0

    # -- drawing --------------------------------------------------------------

    def draw(self) -> None:
        top, _, height, width = self.app.content_region()
        split = min(LEFT_PANE_WIDTH, width // 3 if width >= 60 else LEFT_PANE_WIDTH)
        draw.vsplit(self.app.scr, top, split, height)

        # Left column: top-level categories.
        for i, root in enumerate(self.roots):
            if i >= height:
                break
            attr = curses.A_NORMAL
            if i == self.left:
                attr = curses.A_BOLD | (curses.A_REVERSE if self.pane == "left" else 0)
            draw.addstr(self.app.scr, top + i, 1, draw_clip(root.name, split - 2), attr)

        # Right column: expanded submenu of the selected category.
        rx = split + 2
        rw = width - rx
        for i, (item, depth) in enumerate(self.flat):
            if i >= height:
                break
            prefix = "/" if item.children else " "
            label = f"{'  ' * depth}{prefix}{item.name}"
            attr = curses.A_REVERSE if (self.pane == "right" and i == self.right) else curses.A_NORMAL
            draw.addstr(self.app.scr, top + i, rx, draw_clip(label, rw), attr)

    # -- keys -----------------------------------------------------------------

    def handle_key(self, key: int):
        if key in (curses.KEY_RIGHT, ord("\t")):
            if self.flat:
                self.pane = "right"
            return None
        if key == curses.KEY_LEFT:
            self.pane = "left"
            return None
        if key == curses.KEY_UP:
            self._move(-1)
            return None
        if key == curses.KEY_DOWN:
            self._move(1)
            return None
        if key in ENTER_KEYS:
            return self._activate()
        if key == 27:  # Esc
            self.pane = "left"
            return None
        return None

    def _move(self, delta: int) -> None:
        if self.pane == "left":
            if self.roots:
                self.left = (self.left + delta) % len(self.roots)
                self._rebuild_flat()
        else:
            if self.flat:
                self.right = (self.right + delta) % len(self.flat)

    def _activate(self):
        if self.pane == "left":
            if self.flat:
                self.pane = "right"
            return None
        if not self.flat:
            return None
        item, _ = self.flat[self.right]
        if item.has_action:
            open_action(self.app, str(item.action))
        return None


def draw_clip(text: str, width: int) -> str:
    if width <= 0:
        return ""
    return text if len(text) <= width else text[:width]
