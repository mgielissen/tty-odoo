"""A modal choice popup (overlay) that manages and draws a window itself."""

from __future__ import annotations

import curses

from . import draw
from .layout import pad

ENTER_KEYS = (curses.KEY_ENTER, 10, 13)


class ListPopup:
    """Choice list with an optional search field.

    ``items`` is a list of ``(value, label)``. ``on_select(value)`` is called
    when a choice is made. For searchable popups, ``search`` (a callable that
    maps text -> items) provides new items on every keystroke.
    """

    def __init__(self, title, items, on_select, search=None):
        self.title = title
        self.items = list(items)
        self.on_select = on_select
        self.search = search
        self.cursor = 0
        self.query = ""
        self.closed = False

    def draw(self, scr) -> None:
        h, w = scr.getmaxyx()
        ph = min(len(self.items) + (2 if self.search else 0) + 2, h - 4, 16)
        ph = max(ph, 4)
        pw = min(max(len(self.title) + 4, 40), w - 4)
        y = (h - ph) // 2
        x = (w - pw) // 2
        # Clear the background inside the popup.
        for row in range(y, y + ph):
            draw.addstr(scr, row, x, " " * pw)
        draw.box(scr, y, x, ph, pw)
        draw.addstr(scr, y, x + 2, f" {self.title} ", curses.A_BOLD)

        first_row = y + 1
        if self.search is not None:
            draw.addstr(scr, first_row, x + 2, "search: " + pad(self.query, pw - 12), curses.A_UNDERLINE)
            first_row += 1

        visible = self.items[: ph - (first_row - y) - 1]
        for i, (_value, label) in enumerate(visible):
            attr = curses.A_REVERSE if i == self.cursor else curses.A_NORMAL
            draw.addstr(scr, first_row + i, x + 2, pad(str(label), pw - 4), attr)

    def handle_key(self, key: int) -> None:
        if key == 27:  # Esc
            self.closed = True
        elif key == curses.KEY_UP:
            self.cursor = max(0, self.cursor - 1)
        elif key == curses.KEY_DOWN:
            self.cursor = min(max(0, len(self.items) - 1), self.cursor + 1)
        elif key in ENTER_KEYS:
            if self.items:
                value = self.items[self.cursor][0]
                self.closed = True
                self.on_select(value)
        elif self.search is not None:
            if key in (curses.KEY_BACKSPACE, 127, 8):
                self.query = self.query[:-1]
                self._refresh()
            elif 32 <= key < 127:
                self.query += chr(key)
                self._refresh()

    def _refresh(self) -> None:
        self.items = list(self.search(self.query))
        self.cursor = 0
