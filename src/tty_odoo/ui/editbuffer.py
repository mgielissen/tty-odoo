"""Pure text-input logic for a single input field (curses-free, so testable).

Tracks a text + cursor position and computes a horizontally scrolling
'window' so the cursor stays visible within a fixed width.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EditBuffer:
    text: str = ""
    cursor: int = -1  # -1 => cursor at the end of the text

    def __post_init__(self) -> None:
        if self.cursor < 0:
            self.cursor = len(self.text)
        else:
            self.cursor = min(self.cursor, len(self.text))

    # -- editing --------------------------------------------------------------

    def insert(self, chars: str) -> None:
        self.text = self.text[: self.cursor] + chars + self.text[self.cursor:]
        self.cursor += len(chars)

    def backspace(self) -> None:
        if self.cursor > 0:
            self.text = self.text[: self.cursor - 1] + self.text[self.cursor:]
            self.cursor -= 1

    def delete(self) -> None:
        if self.cursor < len(self.text):
            self.text = self.text[: self.cursor] + self.text[self.cursor + 1:]

    # -- cursor ---------------------------------------------------------------

    def left(self) -> None:
        self.cursor = max(0, self.cursor - 1)

    def right(self) -> None:
        self.cursor = min(len(self.text), self.cursor + 1)

    def home(self) -> None:
        self.cursor = 0

    def end(self) -> None:
        self.cursor = len(self.text)

    def set_text(self, text: str) -> None:
        self.text = text
        self.cursor = len(text)

    # -- display --------------------------------------------------------------

    def view(self, width: int) -> tuple[str, int]:
        """Return ``(visible_text, cursor_column)`` for a field ``width`` wide.

        Scrolls horizontally so the cursor always stays within ``width``. The
        visible text is padded with spaces up to ``width`` (field underline).
        """
        if width <= 0:
            return "", 0
        start = 0
        if self.cursor >= width:
            start = self.cursor - width + 1
        visible = self.text[start: start + width]
        visible = visible.ljust(width)
        return visible, self.cursor - start
