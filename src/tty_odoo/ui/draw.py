"""Low-level drawing helpers on top of curses (safe within screen bounds).

Everything is drawn on a single window (stdscr) with one refresh per frame;
that avoids the classic 'subwindow overwritten by stdscr' pitfall and is easy
to test. Box borders use ACS line characters (DEC special graphics), which on
a real VT220 appear as continuous lines.
"""

from __future__ import annotations

import curses


def safe_curs_set(visibility: int) -> None:
    """``curses.curs_set`` that does not crash on terminals lacking that capability."""
    try:
        curses.curs_set(visibility)
    except curses.error:
        pass


def addstr(win, y: int, x: int, text: str, attr: int = 0) -> None:
    """Write text, clipped at the screen edge; ignores edge errors."""
    if text is None:
        return
    h, w = win.getmaxyx()
    if y < 0 or y >= h:
        return
    if x < 0:
        text = text[-x:]
        x = 0
    if x >= w:
        return
    text = text[: w - x]
    # The bottom-right cell can make curses fail; catch that.
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass


def hline(win, y: int, x: int, n: int, ch=None) -> None:
    h, w = win.getmaxyx()
    if y < 0 or y >= h or n <= 0 or x >= w:
        return
    n = min(n, w - x)
    try:
        win.hline(y, x, ch if ch is not None else curses.ACS_HLINE, n)
    except curses.error:
        pass


def vline(win, y: int, x: int, n: int, ch=None) -> None:
    h, w = win.getmaxyx()
    if x < 0 or x >= w or n <= 0 or y >= h:
        return
    n = min(n, h - y)
    try:
        win.vline(y, x, ch if ch is not None else curses.ACS_VLINE, n)
    except curses.error:
        pass


def _ch(win, y, x, ch) -> None:
    h, w = win.getmaxyx()
    if 0 <= y < h and 0 <= x < w:
        try:
            win.addch(y, x, ch)
        except curses.error:
            pass


def box(win, y: int, x: int, height: int, width: int) -> None:
    """Draw a rectangular border with ACS line characters."""
    if height < 2 or width < 2:
        return
    hline(win, y, x + 1, width - 2)
    hline(win, y + height - 1, x + 1, width - 2)
    vline(win, y + 1, x, height - 2)
    vline(win, y + 1, x + width - 1, height - 2)
    _ch(win, y, x, curses.ACS_ULCORNER)
    _ch(win, y, x + width - 1, curses.ACS_URCORNER)
    _ch(win, y + height - 1, x, curses.ACS_LLCORNER)
    _ch(win, y + height - 1, x + width - 1, curses.ACS_LRCORNER)


def vsplit(win, y: int, x: int, height: int) -> None:
    """Vertical separator line with T-pieces top/bottom (for two-pane)."""
    vline(win, y, x, height)
    _ch(win, y - 1, x, curses.ACS_TTEE)
    _ch(win, y + height, x, curses.ACS_BTEE)
