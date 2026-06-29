from tty_odoo import expr
from tty_odoo.expr import ERROR


def test_constants():
    assert expr.evaluate("True") is True
    assert expr.evaluate("False") is False
    assert expr.evaluate("1") == 1
    assert expr.evaluate("") is False


def test_name_lookup_and_missing_is_false():
    assert expr.evaluate("state", {"state": "draft"}) == "draft"
    assert expr.evaluate("missing", {}) is False


def test_comparison():
    assert expr.truthy("state != 'draft'", {"state": "sent"})
    assert not expr.truthy("state != 'draft'", {"state": "draft"})


def test_in_and_not_in():
    assert expr.truthy("state not in ('sent', 'sale')", {"state": "draft"})
    assert not expr.truthy("state not in ('sent', 'sale')", {"state": "sale"})


def test_boolean_and_not():
    ctx = {"state": "draft", "id": False, "locked": False}
    assert expr.truthy("state != 'draft' or not id or locked", ctx)  # not id => True
    ctx2 = {"state": "sale", "id": 5, "locked": False}
    assert not expr.truthy("state != 'sale' or not id or locked", ctx2)


def test_not_field():
    assert expr.truthy("not authorized_transaction_ids", {"authorized_transaction_ids": []})
    assert not expr.truthy("not authorized_transaction_ids", {"authorized_transaction_ids": [1]})


def test_numeric_comparison_with_entities_decoded():
    # In practice XML yields "&lt;" => "<"; here we test the decoded form.
    assert expr.truthy("on_time_rate < 0", {"on_time_rate": -1})
    assert not expr.truthy("on_time_rate < 0", {"on_time_rate": 5})


def test_error_sentinel_and_default():
    assert expr.evaluate("len(x) +") is ERROR  # syntax error
    assert expr.truthy("def foo(): pass", default=True) is True


def test_disallows_calls():
    # Function calls are not supported => ERROR => default.
    assert expr.evaluate("dangerous()") is ERROR
