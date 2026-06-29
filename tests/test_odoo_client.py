import xmlrpc.client

import pytest

from tty_odoo.odoo_client import (
    OdooAuthError,
    OdooClient,
    OdooConnectionError,
    OdooRPCError,
)


class FakeProxy:
    """Serves both the common and the object endpoint of Odoo."""

    def __init__(self, endpoint, *, uid=7, execute=None, fault=None, error=None):
        self.endpoint = endpoint
        self._uid = uid
        self._execute = execute or (lambda *a, **k: True)
        self._fault = fault
        self._error = error
        self.calls = []

    def authenticate(self, db, user, secret, ctx):
        self.calls.append(("authenticate", db, user, secret))
        if self._error:
            raise self._error
        return self._uid

    def version(self):
        return {"server_version": "18.0"}

    def execute_kw(self, db, uid, secret, model, method, args, kwargs):
        self.calls.append((model, method, args, kwargs))
        if self._fault:
            raise self._fault
        if self._error:
            raise self._error
        return self._execute(model, method, args, kwargs)


def make_client(**proxy_kw):
    proxies = {}

    def factory(endpoint):
        proxies[endpoint] = FakeProxy(endpoint, **proxy_kw)
        return proxies[endpoint]

    client = OdooClient("http://x:8069/", "db", "admin", "secret", proxy_factory=factory)
    return client, proxies


def test_url_is_normalized():
    client, _ = make_client()
    assert client.url == "http://x:8069"


def test_authenticate_sets_uid():
    client, _ = make_client(uid=42)
    assert client.authenticate() == 42
    assert client.uid == 42


def test_authenticate_failure_raises_auth_error():
    client, _ = make_client(uid=False)
    with pytest.raises(OdooAuthError):
        client.authenticate()


def test_execute_before_auth_raises():
    client, _ = make_client()
    with pytest.raises(OdooAuthError):
        client.execute_kw("res.partner", "search_read", [[]])


def test_fault_becomes_rpc_error_with_humanized_message():
    fault = xmlrpc.client.Fault(
        1,
        "Traceback (most recent call last):\n  ...\n"
        "odoo.exceptions.AccessError: You are not allowed to read this record.",
    )
    client, _ = make_client(fault=fault)
    client.authenticate()
    with pytest.raises(OdooRPCError) as exc:
        client.execute_kw("res.partner", "read", [[1]])
    assert str(exc.value) == "AccessError: You are not allowed to read this record."


def test_connection_error_on_oserror():
    client, _ = make_client(error=OSError("connection refused"))
    with pytest.raises(OdooConnectionError):
        client.authenticate()


def test_protocol_error_becomes_connection_error():
    err = xmlrpc.client.ProtocolError("url", 404, "Not Found", {})
    client, _ = make_client(error=err)
    with pytest.raises(OdooConnectionError):
        client.authenticate()


def test_fields_get_is_cached():
    calls = {"n": 0}

    def execute(model, method, args, kwargs):
        if method == "fields_get":
            calls["n"] += 1
        return {"name": {"type": "char"}}

    client, _ = make_client(execute=execute)
    client.authenticate()
    client.fields_get("res.partner")
    client.fields_get("res.partner")
    assert calls["n"] == 1


def test_search_read_passes_pagination_and_order():
    captured = {}

    def execute(model, method, args, kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return []

    client, _ = make_client(execute=execute)
    client.authenticate()
    client.search_read("res.partner", [["is_company", "=", True]],
                       fields=["name"], limit=10, offset=20, order="name desc")
    assert captured["args"] == [[["is_company", "=", True]]]
    assert captured["kwargs"] == {
        "limit": 10, "offset": 20, "fields": ["name"], "order": "name desc",
    }


def test_name_search_returns_int_id_pairs():
    client, _ = make_client(execute=lambda *a: [[3, "Acme"], [5, "Beta"]])
    client.authenticate()
    assert client.name_search("res.partner", "a") == [(3, "Acme"), (5, "Beta")]


def test_create_returns_int_id():
    client, _ = make_client(execute=lambda *a: 99)
    client.authenticate()
    assert client.create("res.partner", {"name": "X"}) == 99


def test_load_view_merges_arch_and_fields():
    def execute(model, method, args, kwargs):
        if method == "get_view":
            return {"arch": "<form/>", "id": 5, "model": model, "models": {}}
        if method == "fields_get":
            return {"name": {"type": "char"}}
        raise AssertionError(method)

    client, _ = make_client(execute=execute)
    client.authenticate()
    view = client.load_view("res.partner", view_type="form")
    assert view["arch"] == "<form/>"
    assert view["fields"] == {"name": {"type": "char"}}
    assert view["view_id"] == 5


def test_load_view_falls_back_to_fields_view_get():
    def execute(model, method, args, kwargs):
        if method == "get_view":
            raise xmlrpc.client.Fault(1, "AttributeError: get_view")
        if method == "fields_view_get":
            return {"arch": "<form/>", "id": 9, "fields": {}}
        if method == "fields_get":
            return {"x": {"type": "char"}}
        raise AssertionError(method)

    client, _ = make_client(execute=execute)
    client.authenticate()
    view = client.load_view("res.partner")
    assert view["view_id"] == 9
    assert view["fields"] == {"x": {"type": "char"}}


def test_load_action_resolves_reference():
    def execute(model, method, args, kwargs):
        assert model == "ir.actions.act_window"
        return [{"id": 42, "name": "Quotations", "res_model": "sale.order",
                 "view_mode": "list,form", "views": []}]

    client, _ = make_client(execute=execute)
    client.authenticate()
    act = client.load_action("ir.actions.act_window,42")
    assert act["res_model"] == "sale.order"
    assert act["type"] == "ir.actions.act_window"


def test_load_menus_queries_ir_ui_menu():
    captured = {}

    def execute(model, method, args, kwargs):
        captured["model"] = model
        return []

    client, _ = make_client(execute=execute)
    client.authenticate()
    client.load_menus()
    assert captured["model"] == "ir.ui.menu"


def test_connect_classmethod_authenticates():
    proxies = {}

    def factory(endpoint):
        proxies[endpoint] = FakeProxy(endpoint, uid=11)
        return proxies[endpoint]

    client = OdooClient.connect("http://x:8069", "db", "u", "s", proxy_factory=factory)
    assert client.uid == 11
