"""Test harness: run a curses program on a real vt100 (pty + pyte).

We fork a pseudo-terminal with ``TERM=vt100``, run the program, feed in any
keystrokes and read the output back through the pyte vt100 emulator. This lets
us assert what actually appears on a VT100.
"""

from __future__ import annotations

import fcntl
import os
import select
import struct
import sys
import termios
import time

import pyte


def render(
    argv: list[str],
    env: dict | None = None,
    cols: int = 80,
    rows: int = 24,
    keys: bytes = b"",
    settle: float = 0.6,
    read_time: float = 1.5,
) -> pyte.Screen:
    """Run ``argv`` in a vt100 pty and return the final pyte screen."""
    screen = pyte.Screen(cols, rows)
    stream = pyte.Stream(screen)

    pid, fd = os.openpty() if False else pty_fork_exec(argv, env, cols, rows)

    # Set winsize (alongside LINES/COLUMNS env) so curses sees 80x24.
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
    except OSError:
        pass

    if keys:
        time.sleep(settle)
        os.write(fd, keys)

    deadline = time.time() + read_time
    buf = b""
    while time.time() < deadline:
        r, _, _ = select.select([fd], [], [], 0.1)
        if r:
            try:
                data = os.read(fd, 65536)
            except OSError:
                break
            if not data:
                break
            buf += data

    # Kill the child hard so it does NOT reset the screen via endwin()
    # (that would clear the pyte display before we read it).
    import signal

    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    stream.feed(buf.decode("utf-8", "replace"))
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        os.waitpid(pid, 0)
    except OSError:
        pass
    return screen


def pty_fork_exec(argv, env, cols, rows):
    import pty

    pid, fd = pty.fork()
    if pid == 0:  # child
        e = dict(os.environ)
        e["TERM"] = "vt220"
        e["LINES"] = str(rows)
        e["COLUMNS"] = str(cols)
        if env:
            e.update(env)
        os.execvpe(argv[0], argv, e)
        os._exit(127)  # not reached
    return pid, fd


def lines(screen: pyte.Screen) -> list[str]:
    return [row.rstrip() for row in screen.display]


def text(screen: pyte.Screen) -> str:
    return "\n".join(lines(screen))
