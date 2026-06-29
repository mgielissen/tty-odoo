from tty_odoo import arch, formlayout
from tty_odoo.formlayout import Embedded, Grid, Notebook, Section

FORM = """
<form string="Sales Order">
  <header>
    <button name="action_confirm" type="object" string="Confirm" invisible="state != 'draft'"/>
    <button name="action_cancel" type="object" string="Cancel"/>
    <field name="state" widget="statusbar"/>
  </header>
  <sheet>
    <div class="oe_button_box" name="button_box">
      <button name="x" type="object" string="Smart"/>
    </div>
    <group>
      <group>
        <field name="partner_id"/>
        <field name="date_order"/>
      </group>
      <group>
        <field name="user_id"/>
      </group>
    </group>
    <separator string="Terms"/>
    <notebook>
      <page string="Order Lines">
        <field name="order_line">
          <list><field name="product_id"/></list>
        </field>
      </page>
      <page string="Other Info">
        <group><field name="note"/></group>
      </page>
    </notebook>
  </sheet>
</form>
"""

META = {
    "partner_id": {"type": "many2one", "string": "Customer"},
    "date_order": {"type": "datetime", "string": "Order Date"},
    "user_id": {"type": "many2one", "string": "Salesperson"},
    "state": {"type": "selection", "string": "Status",
              "selection": [["draft", "Quotation"], ["sale", "Order"]]},
    "order_line": {"type": "one2many", "string": "Order Lines", "relation": "sale.order.line"},
    "note": {"type": "text", "string": "Note"},
}


def model():
    return formlayout.build(arch.parse(FORM), META, "sale.order")


def test_title_and_statusbar():
    m = model()
    assert m.title == "Sales Order"
    assert m.statusbar == "state"


def test_header_buttons_collected():
    m = model()
    names = [b["name"] for b in m.header_buttons]
    assert names == ["action_confirm", "action_cancel"]
    assert m.header_buttons[0]["invisible"] == "state != 'draft'"


def test_smart_button_box_skipped():
    m = model()
    # No item may come from the oe_button_box.
    for it in m.items:
        assert not isinstance(it, Embedded) or it.name != "x"


def test_group_becomes_two_column_grid():
    m = model()
    grid = next(it for it in m.items if isinstance(it, Grid))
    assert len(grid.columns) == 2
    assert [f.name for f in grid.columns[0]] == ["partner_id", "date_order"]
    assert [f.name for f in grid.columns[1]] == ["user_id"]
    assert grid.columns[0][0].label == "Customer"  # from metadata


def test_separator_and_notebook():
    m = model()
    assert any(isinstance(it, Section) and it.title == "Terms" for it in m.items)
    nb = next(it for it in m.items if isinstance(it, Notebook))
    assert [p.title for p in nb.pages] == ["Order Lines", "Other Info"]
    # First page contains the embedded one2many.
    assert any(isinstance(i, Embedded) and i.name == "order_line" for i in nb.pages[0].items)
    # Second page contains a grid with 'note'.
    assert any(isinstance(i, Grid) for i in nb.pages[1].items)
