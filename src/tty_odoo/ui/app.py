"""The curses application: main loop, numbered tab bar and key dispatch."""

from __future__ import annotations

import curses

from ..odoo_client import OdooError
from . import draw
from .screen import Window


class Application:
    """Manages the open windows (tabs) and the curses main loop."""

    def __init__(self, client=None, config_path=None, profile_name=None) -> None:
        self.client = client
        self.config_path = config_path
        self.profile_name = profile_name
        self.windows: list[Window] = []
        self.active = 0
        self.scr = None
        self.running = True
        #: transient message (saved/error); empty => show the window's hint.
        self.status = ""
        self.default_hint = "F10 Quit   digits: switch window"

    # -- lifecycle ------------------------------------------------------------

    def run(self) -> None:
        curses.wrapper(self._main)

    def _main(self, scr) -> None:
        self.scr = scr
        draw.safe_curs_set(0)
        scr.keypad(True)
        _disable_flow_control()
        try:
            curses.use_default_colors()
        except curses.error:
            pass
        if self.client is None:
            from .login_window import LoginWindow

            self.windows = [LoginWindow(self)]
        else:
            from .menu_window import MenuWindow

            self.windows = [MenuWindow(self)]
        self.active = 0
        self._focus(0)
        self.loop()

    def show_menu(self) -> None:
        """Replace the base window with the main menu (after logging in)."""
        from .menu_window import MenuWindow

        self.windows = [MenuWindow(self)]
        self.active = 0
        self._focus(0)

    def loop(self) -> None:
        while self.running:
            self._draw()
            try:
                key = self.scr.getch()
            except KeyboardInterrupt:
                break
            self._dispatch(key)

    # -- windows --------------------------------------------------------------

    def open_window(self, window: Window) -> None:
        self.windows.append(window)
        self.active = len(self.windows) - 1
        self._focus(self.active)

    def close_active(self) -> None:
        if self.active > 0:
            self.windows.pop(self.active)
            self.active = min(self.active, len(self.windows) - 1)
            self._focus(self.active)

    def _focus(self, index: int) -> None:
        self.active = index
        try:
            self.windows[index].on_focus()
        except OdooError as exc:
            self.status = f"Error: {exc}"

    def set_status(self, text: str) -> None:
        self.status = text

    def content_region(self) -> tuple[int, int, int, int]:
        """(top, left, height, width) of the content area (below the tab bar,
        above the status line)."""
        h, w = self.scr.getmaxyx()
        return 1, 0, h - 2, w

    # -- drawing --------------------------------------------------------------

    def _draw(self) -> None:
        self.scr.erase()
        self._draw_tabbar()
        win = self.windows[self.active]
        win.cursor = None
        try:
            win.draw()
        except OdooError as exc:
            top, _, _, _ = self.content_region()
            draw.addstr(self.scr, top + 1, 2, f"Error: {exc}", curses.A_BOLD)
        self._draw_status()
        if win.cursor:
            draw.safe_curs_set(1)
            try:
                self.scr.move(*win.cursor)
            except curses.error:
                pass
        else:
            draw.safe_curs_set(0)
        self.scr.refresh()

    def _draw_tabbar(self) -> None:
        h, w = self.scr.getmaxyx()
        x = 0
        for i, win in enumerate(self.windows):
            label = f" {i + 1} {win.title or '?'} "
            attr = curses.A_REVERSE if i == self.active else curses.A_NORMAL
            draw.addstr(self.scr, 0, x, label, attr)
            x += len(label)
            if x >= w:
                break

    def _draw_status(self) -> None:
        h, w = self.scr.getmaxyx()
        win = self.windows[self.active]
        text = self.status or win.hint or self.default_hint
        draw.addstr(self.scr, h - 1, 0, text.ljust(w - 1), curses.A_REVERSE)

    # -- keys -----------------------------------------------------------------

    def _dispatch(self, key: int) -> None:
        # A new key clears the transient message (the hint then returns).
        self.status = ""
        win = self.windows[self.active]
        # F10 = quit (always).
        if key == curses.KEY_F10:
            self.running = False
            return
        # Digit keys switch windows, unless the window wants raw input.
        if not win.wants_raw_keys() and ord("1") <= key <= ord("9"):
            idx = key - ord("1")
            if idx < len(self.windows):
                self._focus(idx)
            return
        try:
            command = win.handle_key(key)
        except OdooError as exc:
            self.status = f"Error: {exc}"
            return
        self._handle_command(command)

    def _handle_command(self, command) -> None:
        if not command:
            return
        kind = command[0]
        if kind == "open":
            self.open_window(command[1])
        elif kind == "close":
            self.close_active()
        elif kind == "quit":
            self.running = False
        elif kind == "message":
            self.status = command[1]


def _disable_flow_control() -> None:
    """Turn off XON/XOFF (Ctrl-S/Ctrl-Q) so those keys reach the app
    instead of being swallowed by the tty as flow control."""
    try:
        import sys
        import termios

        fd = sys.stdin.fileno()
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~(termios.IXON | termios.IXOFF)
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
    except Exception:
        pass
