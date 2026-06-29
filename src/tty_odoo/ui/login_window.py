"""Login window: choose a connection profile or fill it in manually."""

from __future__ import annotations

import curses

from ..config import Profile, upsert_profile
from ..odoo_client import OdooClient, OdooError
from . import draw
from .editbuffer import EditBuffer
from .menu_window import ENTER_KEYS
from .screen import Window

FIELDS = [("url", "URL"), ("db", "Database"), ("username", "User"),
          ("secret", "Secret (password/API key)")]


class LoginWindow(Window):
    title = "Login"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.buffers = {key: EditBuffer("") for key, _ in FIELDS}
        self.focus = 0
        from .. import config

        self.profiles = config.load_profiles(self.app.config_path)
        self.profile_idx = 0
        if self.profiles:
            self._fill(self.profiles[0])

    def _fill(self, profile: Profile) -> None:
        self.buffers["url"].set_text(profile.url)
        self.buffers["db"].set_text(profile.db)
        self.buffers["username"].set_text(profile.username)
        self.buffers["secret"].set_text(profile.secret)

    def wants_raw_keys(self) -> bool:
        return True

    def draw(self) -> None:
        top, _, height, width = self.app.content_region()
        draw.box(self.app.scr, top, 2, min(12, height), min(64, width - 4))
        draw.addstr(self.app.scr, top, 5, " Connect to Odoo ", curses.A_BOLD)
        for i, (key, label) in enumerate(FIELDS):
            ry = top + 2 + i
            draw.addstr(self.app.scr, ry, 5, label.rjust(26) + ": ")
            buf = self.buffers[key]
            value_w = max(10, min(28, width - 40))
            text = "*" * len(buf.text) if key == "secret" else buf.text
            visible = text[:value_w].ljust(value_w, "_")
            attr = curses.A_REVERSE if i == self.focus else curses.A_NORMAL
            draw.addstr(self.app.scr, ry, 33, visible, attr)
            if i == self.focus:
                self.cursor = (ry, 33 + min(len(text), value_w - 1))
        hint_y = top + 2 + len(FIELDS) + 1
        if self.profiles:
            names = ", ".join(p.name for p in self.profiles)
            draw.addstr(self.app.scr, hint_y, 5, f"Profiles (F4 cycles): {names}")
        self.hint = "Tab/arrow: field   F4: profile   ENTER/F2: connect   F10: quit"

    def handle_key(self, key: int):
        buf = self.buffers[FIELDS[self.focus][0]]
        if key in (ord("\t"), curses.KEY_DOWN):
            self.focus = (self.focus + 1) % len(FIELDS)
        elif key in (curses.KEY_BTAB, curses.KEY_UP):
            self.focus = (self.focus - 1) % len(FIELDS)
        elif key == curses.KEY_F4 and self.profiles:
            self.profile_idx = (self.profile_idx + 1) % len(self.profiles)
            self._fill(self.profiles[self.profile_idx])
        elif key in (curses.KEY_F2, 19) or key in ENTER_KEYS:
            self._connect()
        elif key in (curses.KEY_BACKSPACE, 127, 8):
            buf.backspace()
        elif key == curses.KEY_LEFT:
            buf.left()
        elif key == curses.KEY_RIGHT:
            buf.right()
        elif 32 <= key < 127:
            buf.insert(chr(key))
        return None

    def _connect(self) -> None:
        url = self.buffers["url"].text.strip()
        db = self.buffers["db"].text.strip()
        user = self.buffers["username"].text.strip()
        secret = self.buffers["secret"].text
        if not (url and db and user):
            self.app.set_status("URL, database and user are required.")
            return
        self.app.set_status("Connecting…")
        try:
            client = OdooClient.connect(url, db, user, secret)
        except OdooError as exc:
            self.app.set_status(f"Connection failed: {exc}")
            return
        self.app.client = client
        self.app.show_menu()
