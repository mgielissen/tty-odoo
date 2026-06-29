"""Pure layout helper functions for tables and text (independent of curses)."""

from __future__ import annotations


def truncate(text: str, width: int) -> str:
    """Truncate ``text`` to ``width`` characters."""
    if width <= 0:
        return ""
    text = "" if text is None else str(text)
    return text if len(text) <= width else text[:width]


def pad(text: str, width: int) -> str:
    """Truncate and pad to exactly ``width`` characters."""
    return truncate(text, width).ljust(width)


def column_widths(
    headers: list[str],
    rows: list[list[str]],
    total: int,
    sep: int = 1,
    min_width: int = 3,
) -> list[int]:
    """Distribute ``total`` columns across the table columns.

    Starts with the natural width (max of header and cell content), and shrinks
    proportionally if the whole (including ``sep`` separators between columns)
    does not fit. Returns a width per column (>= ``min_width`` where possible).
    """
    n = len(headers)
    if n == 0:
        return []
    natural = []
    for i, head in enumerate(headers):
        widest = len(head)
        for row in rows:
            if i < len(row):
                widest = max(widest, len(str(row[i])))
        natural.append(max(min_width, widest))

    overhead = sep * (n - 1)
    available = max(0, total - overhead)
    if sum(natural) <= available:
        return natural

    # Shrink proportionally to the available space.
    scale = available / sum(natural)
    widths = [max(min_width, int(w * scale)) for w in natural]
    # Correct rounding so the sum stays <= available.
    while sum(widths) > available and any(w > min_width for w in widths):
        idx = widths.index(max(widths))
        widths[idx] -= 1
    return widths
