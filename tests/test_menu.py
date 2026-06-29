from tty_odoo import menu

ROWS = [
    {"id": 1, "name": "Sales", "parent_id": False, "action": False},
    {"id": 2, "name": "Orders", "parent_id": [1, "Sales"], "action": False},
    {"id": 3, "name": "Quotations", "parent_id": [2, "Orders"],
     "action": "ir.actions.act_window,460"},
    {"id": 4, "name": "Contacts", "parent_id": False, "action": "ir.actions.act_window,9"},
]


def test_build_tree_nests_by_parent():
    roots = menu.build_tree(ROWS)
    assert [r.name for r in roots] == ["Sales", "Contacts"]
    sales = roots[0]
    assert [c.name for c in sales.children] == ["Orders"]
    assert sales.children[0].children[0].name == "Quotations"


def test_has_action():
    roots = menu.build_tree(ROWS)
    assert not roots[0].has_action          # Sales: category
    assert roots[1].has_action              # Contacts: leaf with action
    quotations = roots[0].children[0].children[0]
    assert quotations.action == "ir.actions.act_window,460"


def test_flatten_with_depth():
    roots = menu.build_tree(ROWS)
    flat = menu.flatten(roots[0].children)  # submenu of Sales
    assert [(i.name, d) for i, d in flat] == [("Orders", 0), ("Quotations", 1)]


def test_orphans_with_missing_parent_are_dropped():
    rows = [
        {"id": 1, "name": "Sales", "parent_id": False, "action": False},
        # parent 999 is not in the set -> orphan, must be dropped (not a root).
        {"id": 2, "name": "Verweesd", "parent_id": [999, "Weg"], "action": "x"},
    ]
    roots = menu.build_tree(rows)
    assert [r.name for r in roots] == ["Sales"]


def test_order_preserved():
    rows = [
        {"id": 10, "name": "B", "parent_id": False, "action": False},
        {"id": 11, "name": "A", "parent_id": False, "action": False},
    ]
    assert [r.name for r in menu.build_tree(rows)] == ["B", "A"]
