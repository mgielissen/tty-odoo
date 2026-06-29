"""Thin client for the external XML-RPC API of Odoo 18.0.

Uses only the standard library (``xmlrpc.client``). The ``ServerProxy`` is
injected via a factory so the client can be tested without a real server.

Odoo endpoints:
  - ``<url>/xmlrpc/2/common``  -> ``authenticate(db, user, secret, {})`` -> uid
  - ``<url>/xmlrpc/2/object``  -> ``execute_kw(db, uid, secret, model, method, args, kwargs)``
"""

from __future__ import annotations

import xmlrpc.client
from typing import Any, Callable

ProxyFactory = Callable[[str], Any]


class OdooError(Exception):
    """Base error for all client problems."""


class OdooConnectionError(OdooError):
    """Server unreachable, wrong URL or network problem."""


class OdooAuthError(OdooError):
    """Authentication failed (wrong db/user/secret)."""


class OdooRPCError(OdooError):
    """The server returned an error (e.g. AccessError, ValidationError)."""


def _humanize_fault(fault: xmlrpc.client.Fault) -> str:
    """Extract the gist from an Odoo traceback in ``faultString``.

    Odoo puts the full server-side traceback in ``faultString``; the last
    non-empty line usually contains ``<ExceptionClass>: <message>``.
    """
    text = (fault.faultString or "").rstrip()
    if not text:
        return f"Server error (code {fault.faultCode})"
    last = text.splitlines()[-1].strip()
    # Strip the fully qualified module name before the exception class.
    if ": " in last:
        prefix, message = last.split(": ", 1)
        clsname = prefix.rsplit(".", 1)[-1]
        return f"{clsname}: {message}" if clsname else message
    return last


def _default_proxy(endpoint: str) -> Any:
    return xmlrpc.client.ServerProxy(endpoint, allow_none=True)


class OdooClient:
    """Connection to a single Odoo database for a single user."""

    def __init__(
        self,
        url: str,
        db: str,
        username: str,
        secret: str,
        *,
        proxy_factory: ProxyFactory = _default_proxy,
    ) -> None:
        self.url = url.rstrip("/")
        self.db = db
        self.username = username
        self._secret = secret
        self._proxy_factory = proxy_factory
        self.uid: int | None = None
        self._common = proxy_factory(f"{self.url}/xmlrpc/2/common")
        self._object = proxy_factory(f"{self.url}/xmlrpc/2/object")
        self._fields_cache: dict[str, dict[str, dict]] = {}
        #: context of the logged-in user (language/tz); sent along with every
        #: call so views, labels and menus come back in Odoo's language.
        self.user_context: dict = {}

    # -- connection -----------------------------------------------------------

    @classmethod
    def connect(cls, url: str, db: str, username: str, secret: str, **kw) -> "OdooClient":
        """Create a client and authenticate right away."""
        client = cls(url, db, username, secret, **kw)
        client.authenticate()
        return client

    def _wrap_transport(self, func: Callable[[], Any], *, auth: bool = False) -> Any:
        try:
            return func()
        except xmlrpc.client.Fault as exc:
            raise OdooRPCError(_humanize_fault(exc)) from exc
        except xmlrpc.client.ProtocolError as exc:
            raise OdooConnectionError(f"HTTP {exc.errcode}: {exc.errmsg}") from exc
        except (OSError, ConnectionError) as exc:
            raise OdooConnectionError(str(exc)) from exc

    def authenticate(self) -> int:
        """Authenticate and store the uid. Returns the uid."""
        uid = self._wrap_transport(
            lambda: self._common.authenticate(self.db, self.username, self._secret, {})
        )
        if not uid:
            raise OdooAuthError(
                "Authentication failed: check database, username and secret."
            )
        self.uid = int(uid)
        self._load_user_context()
        return self.uid

    def _load_user_context(self) -> None:
        """Adopt the language/timezone of the logged-in user (best effort)."""
        try:
            context = self.execute_kw("res.users", "context_get", [])
            if isinstance(context, dict):
                self.user_context = context
        except Exception:
            self.user_context = {}

    def version(self) -> dict:
        """Server version information (does not require authentication)."""
        return self._wrap_transport(self._common.version)

    # -- generic call ---------------------------------------------------------

    def execute_kw(
        self,
        model: str,
        method: str,
        args: list | None = None,
        kwargs: dict | None = None,
    ) -> Any:
        """Call ``execute_kw`` on the object endpoint."""
        if self.uid is None:
            raise OdooAuthError("Not authenticated yet; call authenticate() first.")
        call_kwargs = dict(kwargs or {})
        # Send the user context (language/tz) so Odoo returns translated strings.
        if self.user_context:
            call_kwargs["context"] = {**self.user_context, **call_kwargs.get("context", {})}
        return self._wrap_transport(
            lambda: self._object.execute_kw(
                self.db, self.uid, self._secret, model, method, args or [], call_kwargs
            )
        )

    # -- introspection --------------------------------------------------------

    def list_models(self) -> list[dict]:
        """All models (from ``ir.model``), sorted by technical name."""
        return self.execute_kw(
            "ir.model",
            "search_read",
            [[]],
            {"fields": ["model", "name"], "order": "model"},
        )

    def fields_get(self, model: str) -> dict[str, dict]:
        """Field definitions of a model (cached per session)."""
        if model not in self._fields_cache:
            self._fields_cache[model] = self.execute_kw(
                model,
                "fields_get",
                [],
                {"attributes": ["string", "type", "required", "readonly",
                                "relation", "selection", "help"]},
            )
        return self._fields_cache[model]

    # -- reading --------------------------------------------------------------

    def search_read(
        self,
        model: str,
        domain: list | None = None,
        fields: list[str] | None = None,
        limit: int = 80,
        offset: int = 0,
        order: str | None = None,
    ) -> list[dict]:
        kwargs: dict[str, Any] = {"limit": limit, "offset": offset}
        if fields is not None:
            kwargs["fields"] = fields
        if order:
            kwargs["order"] = order
        return self.execute_kw(model, "search_read", [domain or []], kwargs)

    def search_count(self, model: str, domain: list | None = None) -> int:
        return self.execute_kw(model, "search_count", [domain or []])

    def read(self, model: str, ids: list[int], fields: list[str] | None = None) -> list[dict]:
        kwargs = {"fields": fields} if fields is not None else {}
        return self.execute_kw(model, "read", [ids], kwargs)

    def name_search(self, model: str, name: str = "", limit: int = 20) -> list[tuple[int, str]]:
        """Search records by name (for many2one pickers). Returns (id, label) pairs."""
        result = self.execute_kw(model, "name_search", [name], {"limit": limit})
        return [(int(rec_id), label) for rec_id, label in result]

    # -- writing --------------------------------------------------------------

    def create(self, model: str, values: dict) -> int:
        return int(self.execute_kw(model, "create", [values]))

    def write(self, model: str, ids: list[int], values: dict) -> bool:
        return bool(self.execute_kw(model, "write", [ids, values]))

    def unlink(self, model: str, ids: list[int]) -> bool:
        return bool(self.execute_kw(model, "unlink", [ids]))

    def default_get(self, model: str, field_names: list[str]) -> dict:
        """Default values for a new record."""
        return self.execute_kw(model, "default_get", [field_names])

    def name_get(self, model: str, ids: list[int]) -> list[tuple[int, str]]:
        """Labels for records (many2one display)."""
        records = self.execute_kw(
            model, "read", [list(ids)], {"fields": ["display_name"]}
        )
        return [(r["id"], r.get("display_name") or "") for r in records]

    # -- views (arch) ---------------------------------------------------------

    def get_view(self, model: str, view_id=False, view_type: str = "form") -> dict:
        """Odoo 18 ``get_view`` -> {'arch', 'model', 'id', ...}."""
        return self.execute_kw(model, "get_view", [view_id, view_type])

    def fields_view_get(self, model: str, view_id=False, view_type: str = "form") -> dict:
        """Legacy ``fields_view_get`` (Odoo <18) -> {'arch', 'fields', ...}."""
        return self.execute_kw(
            model, "fields_view_get", [],
            {"view_id": view_id or False, "view_type": view_type},
        )

    def load_view(self, model: str, view_id=False, view_type: str = "form") -> dict:
        """Fetch the arch + field metadata for a single view.

        Tries ``get_view`` (Odoo 18) first and falls back to
        ``fields_view_get``. Returns ``{'arch': str, 'fields': {...}, 'view_id': int}``.
        Field metadata always comes from (cached) ``fields_get`` so we have type,
        selection and relation.
        """
        try:
            view = self.get_view(model, view_id, view_type)
        except OdooRPCError:
            view = self.fields_view_get(model, view_id, view_type)
        return {
            "arch": view.get("arch", ""),
            "fields": self.fields_get(model),
            "view_id": view.get("id", view_id),
        }

    # -- menus and actions ----------------------------------------------------

    def load_menus(self) -> list[dict]:
        """All menu items visible to the user (flat; tree via parent_id)."""
        return self.execute_kw(
            "ir.ui.menu", "search_read", [[]],
            {"fields": ["name", "parent_id", "action", "sequence"],
             "order": "sequence, id"},
        )

    def load_action(self, action_ref: str) -> dict:
        """Resolve an action reference ('ir.actions.act_window,42') to a dict."""
        model, raw_id = action_ref.split(",")
        rows = self.execute_kw(
            model, "read", [[int(raw_id)]],
            {"fields": ["name", "res_model", "view_mode", "views",
                        "domain", "context", "target", "search_view_id", "help"]},
        )
        action = rows[0] if rows else {}
        action["type"] = model
        return action
