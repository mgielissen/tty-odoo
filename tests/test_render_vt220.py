"""End-to-end render tests on a real vt220 (pty + pyte), using a FakeClient."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import vtharness  # noqa: E402

FAKEAPP = os.path.join(os.path.dirname(__file__), "fakeapp.py")
SRC = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
ENV = {"PYTHONPATH": SRC}

DOWN = b"\x1b[B"
TAB = b"\t"
ENTER = b"\r"

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="pty/curses not available on Windows"
)


def run(keys=b"", read_time=2.5):
    return vtharness.render([sys.executable, FAKEAPP], env=ENV, keys=keys,
                            settle=0.8, read_time=read_time)


def test_menu_two_panes_render():
    txt = vtharness.text(run())
    # Tab bar + left-hand categories + right-hand submenu.
    assert "1 Menu" in txt
    assert "Sales" in txt
    assert "Contacts" in txt
    assert "Customers" in txt  # submenu of Sales (first category)


def test_open_list_shows_boxed_table_with_records():
    # Sales is selected; Tab to the right pane, ENTER on 'Customers'.
    txt = vtharness.text(run(TAB + ENTER))
    assert "2 Customers" in txt          # new tab
    assert "Acme Corp" in txt            # record
    assert "Amsterdam" in txt            # column value
    assert "N S D < > L F" in txt        # toolbar inside the frame


def test_open_form_shows_view_driven_fields():
    txt = vtharness.text(run(TAB + ENTER + ENTER, read_time=3.0))
    assert "3 Customers" in txt          # form tab opened from the list
    assert "Acme Corp" in txt            # name field
    assert "Email" in txt and "City" in txt
    assert "Notes" in txt                # notebook page


def test_edit_field_and_save():
    CTRL_S = b"\x13"
    # list -> form -> ENTER (edit 'name') -> type '!' -> ENTER (commit) -> Ctrl-S
    keys = TAB + ENTER + ENTER + ENTER + b"!" + ENTER + CTRL_S
    txt = vtharness.text(run(keys, read_time=3.0))
    assert "saved" in txt                # status line after write
