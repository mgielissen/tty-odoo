"""Form window: renders a record from the Odoo form-arch and edits it."""

from __future__ import annotations

import curses

from .. import arch, expr
from .. import fields as fld
from .. import formlayout
from ..formlayout import Embedded, Grid, Notebook, Section
from . import draw
from .editbuffer import EditBuffer
from .layout import column_widths, pad
from .menu_window import ENTER_KEYS
from .popup import ListPopup
from .screen import Window

CTRL_S = 19


class FormWindow(Window):
    toolbar = "N S D < > L F"

    def __init__(self, app, model: str, record_id, action: dict) -> None:
        super().__init__(app)
        self.model = model
        self.action = action
        self.record_id = record_id
        self.title = (action.get("name") or model)[:18]
        self.fields_meta: dict = {}
        self.form: formlayout.FormModel | None = None
        self.record: dict = {}
        self.values: dict = {}
        self.m2o_labels: dict = {}
        self.active_pages: dict = {}
        self.focus_name: str | None = None
        self.editing: EditBuffer | None = None
        self.editing_name: str | None = None
        self.popup: ListPopup | None = None
        self.embedded_cache: dict = {}
        self._focusable: list = []
        self.loaded = False

    # -- loading --------------------------------------------------------------

    def on_focus(self) -> None:
        if self.loaded:
            return
        view = self.app.client.load_view(self.model, _view_id(self.action, "form"), "form")
        self.fields_meta = view["fields"]
        self.form = formlayout.build(arch.parse(view["arch"]), self.fields_meta, self.model)
        self._reload()
        self.loaded = True

    def _readable(self) -> list[str]:
        return [n for n, d in self.fields_meta.items()
                if fld.field_kind(d) != fld.KIND_BINARY]

    def _reload(self) -> None:
        self.values.clear()
        self.embedded_cache.clear()
        if self.record_id is not None:
            rows = self.app.client.read(self.model, [self.record_id], self._readable())
            self.record = rows[0] if rows else {}
        else:
            self.record = self.app.client.default_get(self.model, self._readable())

    # -- value/context --------------------------------------------------------

    def _value(self, name):
        return self.values[name] if name in self.values else self.record.get(name, False)

    def _context(self) -> dict:
        ctx = {}
        merged = dict(self.record)
        merged.update(self.values)
        for key, val in merged.items():
            if isinstance(val, (list, tuple)) and len(val) == 2 and isinstance(val[0], int):
                ctx[key] = val[0]
            else:
                ctx[key] = val
        ctx.setdefault("id", self.record.get("id", self.record_id or False))
        return ctx

    def _editable(self, fieldobj) -> bool:
        if not fld.is_editable(fieldobj.meta):
            return False
        return not expr.truthy(fieldobj.node.get("readonly"), self._context(), default=False)

    def _visible(self, node) -> bool:
        return not expr.truthy(node.get("invisible"), self._context(), default=False)

    def _field_visible(self, fieldobj) -> bool:
        ctx = self._context()
        if expr.truthy(fieldobj.node.get("invisible"), ctx, default=False):
            return False
        return not any(expr.truthy(e, ctx, default=False) for e in getattr(fieldobj, "inv", []))

    def _display(self, fieldobj) -> str:
        name = fieldobj.name
        value = self._value(name)
        if fld.field_kind(fieldobj.meta) == fld.KIND_MANY2ONE and name in self.values:
            return self.m2o_labels.get(name, "")
        return fld.format_value(fieldobj.meta, value)

    # -- drawing --------------------------------------------------------------

    def draw(self) -> None:
        top, _, height, width = self.app.content_region()
        self._focusable = []
        if self.focus_name is None:
            pass
        y = top
        body_bottom = top + height - 3  # room for the action bar (2 lines)
        ctx_state = {"y": y, "bottom": body_bottom, "width": width}
        self._draw_items(self.form.items, ctx_state)
        self._draw_action_bar(top + height - 2, width)

        # Stabilize focus.
        names = [f.name for f in self._focusable]
        if self.focus_name not in names:
            self.focus_name = names[0] if names else None

        self._set_statusline()
        if self.popup:
            self.popup.draw(self.app.scr)

    def _draw_items(self, items, st) -> None:
        for item in items:
            if st["y"] >= st["bottom"]:
                return
            if isinstance(item, Grid):
                self._draw_grid(item, st)
            elif isinstance(item, Section):
                draw.addstr(self.app.scr, st["y"], 2, "── " + item.title, curses.A_BOLD)
                st["y"] += 1
            elif isinstance(item, Notebook):
                self._draw_notebook(item, st)
            elif isinstance(item, Embedded):
                if self._field_visible(item):
                    self._draw_embedded(item, st)

    def _draw_grid(self, grid: Grid, st) -> None:
        width = st["width"]
        cols = grid.columns
        ncols = max(1, len(cols))
        colw = (width - 2) // ncols
        rows = max((len(c) for c in cols), default=0)
        start_y = st["y"]
        for ci, col in enumerate(cols):
            cx = 2 + ci * colw
            label_w = min(16, max(8, colw // 2 - 1))
            for ri, fieldobj in enumerate(col):
                if not self._field_visible(fieldobj):
                    continue
                ry = start_y + ri
                if ry >= st["bottom"]:
                    break
                value_w = max(4, colw - label_w - 2)
                self._draw_field(fieldobj, ry, cx, label_w, value_w)
        st["y"] = start_y + rows

    def _draw_field(self, fieldobj, ry, x, label_w, value_w) -> None:
        label = fieldobj.label[:label_w].rjust(label_w)
        draw.addstr(self.app.scr, ry, x, label + ": ", curses.A_NORMAL)
        vx = x + label_w + 2
        editable = self._editable(fieldobj)
        is_focus = fieldobj.name == self.focus_name
        if editable:
            self._focusable.append(fieldobj)
        if self.editing and self.editing_name == fieldobj.name:
            visible, col = self.editing.view(value_w)
            draw.addstr(self.app.scr, ry, vx, visible, curses.A_REVERSE)
            self.cursor = (ry, vx + min(col, value_w - 1))
            return
        text = self._display(fieldobj)
        fill = "_" if editable else " "
        shown = (text[:value_w]).ljust(value_w, fill)
        attr = curses.A_REVERSE if is_focus else curses.A_NORMAL
        draw.addstr(self.app.scr, ry, vx, shown, attr)

    def _draw_notebook(self, nb: Notebook, st) -> None:
        idx = self.active_pages.get(id(nb), 0)
        idx = max(0, min(idx, len(nb.pages) - 1))
        self.active_pages[id(nb)] = idx
        # Tab headers.
        x = 2
        for i, page in enumerate(nb.pages):
            label = f" {page.title} "
            attr = curses.A_REVERSE if i == idx else curses.A_BOLD
            draw.addstr(self.app.scr, st["y"], x, label, attr)
            x += len(label) + 1
        st["y"] += 2
        self._draw_items(nb.pages[idx].items, st)

    def _draw_embedded(self, emb: Embedded, st) -> None:
        draw.addstr(self.app.scr, st["y"], 2, emb.label, curses.A_BOLD)
        st["y"] += 1
        columns, rows = self._embedded_data(emb)
        width = st["width"]
        avail_h = st["bottom"] - st["y"]
        if avail_h < 3:
            return
        headers = [c["string"] for c in columns]
        widths = column_widths(headers, rows, total=width - 4, sep=1)
        box_h = min(len(rows) + 3, avail_h)
        draw.box(self.app.scr, st["y"], 1, box_h, width - 2)
        xs, x = [], 2
        for i, wcol in enumerate(widths):
            xs.append(x)
            x += wcol + 1
        for i, head in enumerate(headers):
            draw.addstr(self.app.scr, st["y"] + 1, xs[i], pad(head, widths[i]), curses.A_BOLD)
        for r, row in enumerate(rows):
            ry = st["y"] + 2 + r
            if ry >= st["y"] + box_h - 1:
                break
            for i, cell in enumerate(row):
                draw.addstr(self.app.scr, ry, xs[i], pad(str(cell), widths[i]))
        st["y"] += box_h

    def _embedded_data(self, emb: Embedded):
        if emb.name in self.embedded_cache:
            return self.embedded_cache[emb.name]
        relation = emb.meta.get("relation")
        ids = self._value(emb.name) or []
        ids = [i for i in ids if isinstance(i, int)]
        list_node = next((n for n in emb.node.iter() if n.tag in ("list", "tree")), None)
        rel_meta = self.app.client.fields_get(relation) if relation else {}
        columns = (arch.list_columns(list_node, rel_meta) if list_node else None) or [
            {"name": "display_name", "string": "Name", "type": "char"}]
        names = [c["name"] for c in columns]
        recs = self.app.client.read(relation, ids[:8], names) if ids else []
        rows = [[fld.format_value(rel_meta.get(c["name"], {"type": c["type"]}), rec.get(c["name"]))
                 for c in columns] for rec in recs]
        self.embedded_cache[emb.name] = (columns, rows)
        return columns, rows

    def _draw_action_bar(self, y, width) -> None:
        parts = []
        if self.form.statusbar:
            meta = self.fields_meta.get(self.form.statusbar, {})
            state = fld.format_value(meta, self._value(self.form.statusbar))
            parts.append(f"{meta.get('string', 'Status')}: {state}")
        for btn in self._visible_buttons():
            parts.append(f"[{btn['string']}]")
        draw.addstr(self.app.scr, y, 2, "  ".join(parts)[: width - 4])

    def _visible_buttons(self) -> list[dict]:
        ctx = self._context()
        return [b for b in self.form.header_buttons
                if not expr.truthy(b.get("invisible"), ctx, default=False)]

    def _set_statusline(self) -> None:
        if self.editing:
            hint = "ENTER confirm  Esc cancel"
        else:
            hint = "Tab/arrow field  ENTER edit  F2 save  F3 actions  ←/→ tab  Esc back"
        verb = "new" if self.record_id is None else f"#{self.record_id}"
        self.hint = f"{self.form.title} ({verb})   {hint}"

    # -- keys -----------------------------------------------------------------

    def wants_raw_keys(self) -> bool:
        return self.editing is not None or self.popup is not None

    def handle_key(self, key: int):
        if self.popup is not None:
            self.popup.handle_key(key)
            if self.popup.closed:
                self.popup = None
            return None
        if self.editing is not None:
            return self._handle_edit_key(key)
        return self._handle_nav_key(key)

    def _handle_nav_key(self, key: int):
        if key in (curses.KEY_F2, CTRL_S):
            self._save()
        elif key == curses.KEY_F3:
            self._open_actions()
        elif key in (ord("\t"), curses.KEY_DOWN):
            self._move_focus(1)
        elif key in (curses.KEY_BTAB, curses.KEY_UP):
            self._move_focus(-1)
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
            self._switch_page(1 if key == curses.KEY_RIGHT else -1)
        elif key in ENTER_KEYS:
            self._activate_focus()
        elif key == 27:
            return ("close",)
        elif 32 <= key < 127:
            self._start_typing(chr(key))
        return None

    def _handle_edit_key(self, key: int):
        if key == 27:
            self.editing = None
            self.editing_name = None
        elif key in ENTER_KEYS or key == ord("\t"):
            self._commit_edit(advance=(key == ord("\t")))
        elif key in (curses.KEY_BACKSPACE, 127, 8):
            self.editing.backspace()
        elif key == curses.KEY_DC:
            self.editing.delete()
        elif key == curses.KEY_LEFT:
            self.editing.left()
        elif key == curses.KEY_RIGHT:
            self.editing.right()
        elif key == curses.KEY_HOME:
            self.editing.home()
        elif key == curses.KEY_END:
            self.editing.end()
        elif 32 <= key < 127:
            self.editing.insert(chr(key))
        return None

    # -- focus & editing ------------------------------------------------------

    def _focus_field(self):
        return next((f for f in self._focusable if f.name == self.focus_name), None)

    def _move_focus(self, delta: int) -> None:
        names = [f.name for f in self._focusable]
        if not names:
            return
        if self.focus_name in names:
            i = (names.index(self.focus_name) + delta) % len(names)
        else:
            i = 0
        self.focus_name = names[i]

    def _switch_page(self, delta: int) -> None:
        for item in _iter_notebooks(self.form.items):
            cur = self.active_pages.get(id(item), 0)
            self.active_pages[id(item)] = max(0, min(cur + delta, len(item.pages) - 1))
            return

    def _activate_focus(self) -> None:
        fieldobj = self._focus_field()
        if fieldobj is None:
            return
        kind = fld.field_kind(fieldobj.meta)
        if kind == fld.KIND_BOOL:
            self.values[fieldobj.name] = not bool(self._value(fieldobj.name))
        elif kind == fld.KIND_SELECTION:
            self._open_selection(fieldobj)
        elif kind == fld.KIND_MANY2ONE:
            self._open_many2one(fieldobj)
        else:
            self._begin_edit(fieldobj)

    def _start_typing(self, ch: str) -> None:
        fieldobj = self._focus_field()
        if fieldobj is None:
            return
        kind = fld.field_kind(fieldobj.meta)
        if kind in (fld.KIND_CHAR, fld.KIND_TEXT, fld.KIND_INT, fld.KIND_FLOAT,
                    fld.KIND_DATE, fld.KIND_DATETIME):
            self._begin_edit(fieldobj, seed="")
            self.editing.insert(ch)

    def _begin_edit(self, fieldobj, seed=None) -> None:
        if seed is None:
            seed = fld.input_text(fieldobj.meta, self._value(fieldobj.name))
        self.editing = EditBuffer(seed)
        self.editing_name = fieldobj.name

    def _commit_edit(self, advance: bool) -> None:
        fieldobj = next((f for f in self._focusable if f.name == self.editing_name), None)
        if fieldobj is not None:
            try:
                self.values[fieldobj.name] = fld.parse_input(fieldobj.meta, self.editing.text)
            except ValueError as exc:
                self.app.set_status(f"{fieldobj.label}: {exc}")
                return
        self.editing = None
        self.editing_name = None
        if advance:
            self._move_focus(1)

    def _open_selection(self, fieldobj) -> None:
        options = [(k, lbl) for k, lbl in fieldobj.meta.get("selection") or []]

        def on_select(value):
            self.values[fieldobj.name] = value

        self.popup = ListPopup(fieldobj.label, options, on_select)

    def _open_many2one(self, fieldobj) -> None:
        relation = fieldobj.meta.get("relation")

        def search(text):
            try:
                return self.app.client.name_search(relation, text)
            except Exception:
                return []

        def on_select(value):
            self.values[fieldobj.name] = value
            label = next((lbl for v, lbl in items if v == value), "")
            self.m2o_labels[fieldobj.name] = label

        items = self.app.client.name_search(relation, "")
        self.popup = ListPopup(fieldobj.label, items, on_select, search=search)

    def _open_actions(self) -> None:
        buttons = self._visible_buttons()
        options = [(b, b["string"]) for b in buttons]
        if not options:
            self.app.set_status("No actions available.")
            return
        self.popup = ListPopup("Actions", options, self._run_button)

    def _run_button(self, btn: dict) -> None:
        if self.record_id is None:
            self.app.set_status("Save first before running an action.")
            return
        if btn.get("type") in ("object", "workflow") and btn.get("name") and not str(btn["name"]).isdigit():
            try:
                self.app.client.execute_kw(self.model, btn["name"], [[self.record_id]])
                self.app.set_status(f"Action '{btn['string']}' executed.")
                self._reload()
            except Exception as exc:  # OdooError or other
                self.app.set_status(f"Action failed: {exc}")
        else:
            self.app.set_status(f"Action type '{btn.get('type')}' not supported.")

    # -- saving ---------------------------------------------------------------

    def _save(self) -> None:
        if not self.values:
            self.app.set_status("No changes.")
            return
        payload = dict(self.values)
        try:
            if self.record_id is None:
                payload = {k: v for k, v in payload.items() if v is not False}
                self.record_id = self.app.client.create(self.model, payload)
                self.app.set_status(f"Record {self.record_id} created.")
            else:
                self.app.client.write(self.model, [self.record_id], payload)
                self.app.set_status(f"Record {self.record_id} saved.")
            self._reload()
        except Exception as exc:  # OdooError
            self.app.set_status(f"Save failed: {exc}")


def _view_id(action: dict, view_type: str):
    for vid, vtype in action.get("views") or []:
        if vtype == view_type:
            return vid or False
    return False


def _iter_notebooks(items):
    for item in items:
        if isinstance(item, Notebook):
            yield item
