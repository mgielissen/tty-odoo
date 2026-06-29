"""A tty-odoo Application backed by an in-memory FakeClient, for vt220 render tests.

When run as a script (``python tests/fakeapp.py`` with PYTHONPATH=src) it starts
the real curses Application with made-up menus/views/records — no Odoo needed.
"""

from __future__ import annotations

MENUS = [
    {"id": 1, "name": "Sales", "parent_id": False, "action": False, "sequence": 1},
    {"id": 2, "name": "Customers", "parent_id": [1, "Sales"],
     "action": "ir.actions.act_window,10", "sequence": 1},
    {"id": 3, "name": "Contacts", "parent_id": False, "action": False, "sequence": 2},
]

LIST_ARCH = (
    '<list string="Customers">'
    '<field name="name"/><field name="email"/><field name="city"/>'
    "</list>"
)
FORM_ARCH = (
    '<form string="Contact">'
    "<sheet>"
    "<group>"
    '<group><field name="name"/><field name="email"/></group>'
    '<group><field name="city"/><field name="is_company"/></group>'
    "</group>"
    "<notebook>"
    '<page string="Notes"><group><field name="comment"/></group></page>'
    "</notebook>"
    "</sheet></form>"
)
FIELDS = {
    "name": {"type": "char", "string": "Name"},
    "email": {"type": "char", "string": "Email"},
    "city": {"type": "char", "string": "City"},
    "is_company": {"type": "boolean", "string": "Is a Company"},
    "comment": {"type": "text", "string": "Notes"},
    "display_name": {"type": "char", "string": "Name"},
}
RECORDS = [
    {"id": 1, "name": "Acme Corp", "email": "info@acme.test", "city": "Bangkok",
     "is_company": True, "comment": False, "display_name": "Acme Corp"},
    {"id": 2, "name": "Jan Jansen", "email": "jan@x.test", "city": "Amsterdam",
     "is_company": False, "comment": False, "display_name": "Jan Jansen"},
]


class FakeClient:
    def load_menus(self):
        return MENUS

    def load_action(self, ref):
        return {"name": "Customers", "res_model": "res.partner",
                "view_mode": "list,form", "views": [], "domain": "[]", "type": "ir.actions.act_window"}

    def load_view(self, model, view_id=False, view_type="form"):
        arch = LIST_ARCH if view_type in ("list", "tree") else FORM_ARCH
        return {"arch": arch, "fields": FIELDS, "view_id": 1}

    def fields_get(self, model):
        return FIELDS

    def search_count(self, model, domain=None):
        return len(RECORDS)

    def search_read(self, model, domain=None, fields=None, limit=80, offset=0, order=None):
        return RECORDS[offset:offset + limit]

    def read(self, model, ids, fields=None):
        return [r for r in RECORDS if r["id"] in ids]

    def default_get(self, model, names):
        return {}

    def name_search(self, model, name="", limit=20):
        return [(1, "Acme Corp")]

    def create(self, model, values):
        return 99

    def write(self, model, ids, values):
        return True

    def unlink(self, model, ids):
        return True

    def execute_kw(self, *a, **k):
        return True


def main():
    from tty_odoo.ui.app import Application

    Application(FakeClient()).run()


if __name__ == "__main__":
    main()
