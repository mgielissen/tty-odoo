from tty_odoo import arch

FORM = """
<form string="Sales Order">
  <header>
    <button name="action_confirm" type="object" string="Confirm" invisible="state != 'draft'"/>
    <field name="state" widget="statusbar"/>
  </header>
  <sheet>
    <group>
      <group>
        <field name="partner_id"/>
        <field name="date_order"/>
      </group>
      <group>
        <field name="user_id"/>
      </group>
    </group>
    <notebook>
      <page string="Order Lines">
        <field name="order_line">
          <list>
            <field name="product_id"/>
            <field name="product_uom_qty"/>
            <field name="price_unit"/>
          </list>
        </field>
      </page>
      <page string="Other Info">
        <field name="note"/>
      </page>
    </notebook>
  </sheet>
</form>
"""

LIST = """
<list string="Quotations">
  <header><button name="x" type="action" string="Create"/></header>
  <field name="message_needaction" column_invisible="True"/>
  <field name="name" string="Number"/>
  <field name="partner_id"/>
  <field name="commitment_date" optional="hide"/>
  <field name="amount_total" widget="monetary"/>
</list>
"""


def test_parse_returns_root_form():
    root = arch.parse(FORM)
    assert root.tag == "form"
    assert root.get("string") == "Sales Order"


def test_findall_and_iter_fields():
    root = arch.parse(FORM)
    header = root.findall("header")[0]
    assert header.findall("button")[0].get("name") == "action_confirm"
    field_names = [f.get("name") for f in root.iter_fields()]
    assert "partner_id" in field_names
    assert "order_line" in field_names
    assert "product_id" in field_names  # nested in the embedded list


def test_notebook_pages_present():
    root = arch.parse(FORM)
    pages = [n for n in root.iter() if n.tag == "page"]
    assert [p.get("string") for p in pages] == ["Order Lines", "Other Info"]


def test_entities_are_decoded():
    root = arch.parse('<form><field name="x" invisible="a &lt; 0"/></form>')
    fld = next(root.iter_fields())
    assert fld.get("invisible") == "a < 0"


def test_list_columns_skips_invisible_and_hidden():
    root = arch.parse(LIST)
    meta = {
        "name": {"type": "char", "string": "Name"},
        "partner_id": {"type": "many2one", "string": "Customer"},
        "amount_total": {"type": "monetary", "string": "Total"},
    }
    cols = arch.list_columns(root, meta)
    names = [c["name"] for c in cols]
    assert names == ["name", "partner_id", "amount_total"]
    assert cols[0]["string"] == "Number"  # arch string wins over metadata
    assert cols[1]["type"] == "many2one"
