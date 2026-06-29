"""List window: a paginated box table from an Odoo list view."""

from __future__ import annotations

import curses

from .. import arch
from .. import fields as fld
from . import draw
from .actions import parse_domain, view_id_for
from .layout import column_widths, pad
from .menu_window import ENTER_KEYS
from .screen import Window


class ListWindow(Window):
    toolbar = "N S D < > L F"

    def __init__(self, app, model: str, action: dict) -> None:
        super().__init__(app)
        self.model = model
        self.action = action
        self.title = (action.get("name") or model)[:18]
        self.columns: list[dict] = []
        self.fields_meta: dict = {}
        self.records: list[dict] = []
        self.domain = parse_domain(action.get("domain"))
        self.offset = 0
        self.total = 0
        self.cursor_row = 0
        self.loaded = False
        self._page_key = None
        self._confirm_delete = None

    def on_focus(self) -> None:
        if not self.loaded:
            vid = view_id_for(self.action, "list")
            view = self.app.client.load_view(self.model, vid, "list")
            root = arch.parse(view["arch"])
            self.fields_meta = view["fields"]
            self.columns = arch.list_columns(root, self.fields_meta) or self._fallback_columns()
            self.loaded = True

    def _fallback_columns(self) -> list[dict]:
        return [{"name": "display_name", "string": "Name", "type": "char", "widget": None}]

    # -- data -----------------------------------------------------------------

    def _page_rows(self, height: int) -> int:
        # box (2) + header (1) = 3 lines of overhead.
        return max(1, height - 3)

    def _ensure_loaded(self, page_rows: int) -> None:
        key = (self.offset, page_rows)
        if key == self._page_key:
            return
        names = [c["name"] for c in self.columns]
        self.total = self.app.client.search_count(self.model, self.domain)
        self.records = self.app.client.search_read(
            self.model, self.domain, fields=names, limit=page_rows, offset=self.offset,
        )
        self._page_key = key
        self.cursor_row = min(self.cursor_row, max(0, len(self.records) - 1))

    # -- drawing --------------------------------------------------------------

    def draw(self) -> None:
        top, _, height, width = self.app.content_region()
        page_rows = self._page_rows(height)
        self._ensure_loaded(page_rows)

        headers = [c["string"] for c in self.columns]
        rows_str = [
            [fld.format_value(self.fields_meta.get(c["name"], {"type": c["type"]}), rec.get(c["name"]))
             for c in self.columns]
            for rec in self.records
        ]
        widths = column_widths(headers, rows_str, total=width - 2, sep=1)

        draw.box(self.app.scr, top, 0, height, width)
        # Toolbar glyphs in the top-right of the upper border.
        draw.addstr(self.app.scr, top, max(1, width - len(self.toolbar) - 2), self.toolbar)

        # Column positions + vertical separator lines over the full height.
        xs = []
        x = 1
        for i, wcol in enumerate(widths):
            xs.append(x)
            x += wcol
            if i < len(widths) - 1:
                draw.vline(self.app.scr, top + 1, x, height - 2)
                draw._ch(self.app.scr, top, x, curses.ACS_TTEE)
                draw._ch(self.app.scr, top + height - 1, x, curses.ACS_BTEE)
                x += 1

        # Header.
        for i, head in enumerate(headers):
            draw.addstr(self.app.scr, top + 1, xs[i], pad(head, widths[i]), curses.A_BOLD)

        # Rows.
        for r, cells in enumerate(rows_str):
            ry = top + 2 + r
            if ry >= top + height - 1:
                break
            attr = curses.A_REVERSE if r == self.cursor_row else curses.A_NORMAL
            for i, cell in enumerate(cells):
                draw.addstr(self.app.scr, ry, xs[i], pad(cell, widths[i]), attr)

        shown_to = self.offset + len(self.records)
        self.hint = (
            f"{self.title}: {self.offset + 1 if self.records else 0}-{shown_to}/{self.total}"
            "   ENTER open  n new  d delete  </> page  Esc back"
            + ("   DELETE? y/n" if self._confirm_delete is not None else "")
        )

    # -- keys -----------------------------------------------------------------

    def handle_key(self, key: int):
        if self._confirm_delete is not None:
            if key in (ord("y"), ord("Y")):
                self._delete(self._confirm_delete)
            self._confirm_delete = None
            return None
        if key == curses.KEY_UP:
            self._move(-1)
        elif key == curses.KEY_DOWN:
            self._move(1)
        elif key in (curses.KEY_NPAGE, ord(">")):
            self._page(1)
        elif key in (curses.KEY_PPAGE, ord("<")):
            self._page(-1)
        elif key in ENTER_KEYS:
            return self._open_form(self._current_id())
        elif key in (ord("n"), ord("N")):
            return self._open_form(None)
        elif key in (ord("d"), ord("D")):
            if self._current_id() is not None:
                self._confirm_delete = self._current_id()
        elif key in (ord("r"), ord("R")):
            self._page_key = None
        elif key == 27:
            return ("close",)
        return None

    def _move(self, delta: int) -> None:
        new = self.cursor_row + delta
        if new < 0:
            if self.offset > 0:
                self._page(-1)
                self.cursor_row = 10 ** 6  # go to the bottom; clamped after load
            return
        if new >= len(self.records):
            if self.offset + len(self.records) < self.total:
                self._page(1)
            return
        self.cursor_row = new

    def _page(self, direction: int) -> None:
        height = self.app.content_region()[2]
        page_rows = self._page_rows(height)
        if direction > 0 and self.offset + page_rows < self.total:
            self.offset += page_rows
            self.cursor_row = 0
        elif direction < 0 and self.offset > 0:
            self.offset = max(0, self.offset - page_rows)
            self.cursor_row = 0
        self._page_key = None

    def _current_id(self):
        if 0 <= self.cursor_row < len(self.records):
            return self.records[self.cursor_row]["id"]
        return None

    def _open_form(self, record_id):
        from .form_window import FormWindow

        return ("open", FormWindow(self.app, self.model, record_id, self.action))

    def _delete(self, record_id) -> None:
        self.app.client.unlink(self.model, [record_id])
        self._page_key = None
        self.app.set_status(f"Record {record_id} deleted.")
