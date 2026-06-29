"""Base class for a 'window' (a tab in the numbered bar at the top)."""

from __future__ import annotations


class Window:
    """One screen/tab. Subclasses draw content and process keys.

    A ``handle_key`` may return a command tuple that the :class:`Application`
    handles, e.g. ``("open", window)``, ``("close",)``, ``("message", text)``.
    """

    #: Short title for the tab bar (e.g. "Menu", "Quotations").
    title: str = ""
    #: Toolbar glyphs at the top-right of the frame (New/Save/Delete/prev/next/List/Form).
    toolbar: str = ""

    def __init__(self, app) -> None:
        self.app = app
        #: optional (y, x) where the hardware cursor should be (edit mode).
        self.cursor = None
        #: fixed hint for the status line (overridden by transient messages).
        self.hint = ""

    def on_focus(self) -> None:
        """Called when this window becomes active (lazy loading)."""

    def wants_raw_keys(self) -> bool:
        """True if this window wants all keys (e.g. while editing a field),
        so the global digit shortcuts for tab switching don't hijack them."""
        return False

    def draw(self) -> None:  # pragma: no cover - override
        raise NotImplementedError

    def handle_key(self, key: int):  # pragma: no cover - override
        return None
