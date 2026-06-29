from tty_odoo.ui.editbuffer import EditBuffer
from tty_odoo.ui import layout


# -- EditBuffer ---------------------------------------------------------------

def test_insert_and_cursor():
    b = EditBuffer()
    b.insert("hallo")
    assert b.text == "hallo" and b.cursor == 5


def test_backspace_and_delete():
    b = EditBuffer("abc", cursor=2)
    b.backspace()
    assert b.text == "ac" and b.cursor == 1
    b.delete()
    assert b.text == "a"


def test_cursor_movement_bounds():
    b = EditBuffer("ab")  # cursor starts at the end (2)
    assert b.cursor == 2
    b.right()
    assert b.cursor == 2  # clamped
    b.home()
    assert b.cursor == 0
    b.left()
    assert b.cursor == 0  # clamped
    b.end()
    assert b.cursor == 2


def test_view_pads_to_width():
    b = EditBuffer("hi")
    visible, col = b.view(6)
    assert visible == "hi    " and col == 2


def test_view_scrolls_to_keep_cursor_visible():
    b = EditBuffer("0123456789")  # cursor at end (10)
    visible, col = b.view(4)
    assert len(visible) == 4
    assert col == 3  # cursor within width
    assert visible == "789 "


# -- layout -------------------------------------------------------------------

def test_truncate_and_pad():
    assert layout.truncate("hello", 3) == "hel"
    assert layout.pad("hi", 5) == "hi   "


def test_column_widths_fit_natural():
    widths = layout.column_widths(["A", "BB"], [["xxxx", "y"]], total=40)
    assert widths == [4, 3]  # max(len header, cells), min_width 3


def test_column_widths_shrink_when_too_wide():
    widths = layout.column_widths(
        ["aaaaaaaaaa", "bbbbbbbbbb", "cccccccccc"],
        [["1234567890", "1234567890", "1234567890"]],
        total=18,
        sep=1,
    )
    assert sum(widths) + 2 <= 18  # fits within total including separators
    assert all(w >= 3 for w in widths)
