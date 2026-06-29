"""Open an Odoo action (ir.actions.act_window) as a list or form window."""

from __future__ import annotations

import ast


def parse_domain(domain) -> list:
    """Convert an act_window domain (string or list) into a list."""
    if isinstance(domain, list):
        return domain
    if not domain:
        return []
    try:
        value = ast.literal_eval(domain)
        return value if isinstance(value, list) else []
    except (ValueError, SyntaxError):
        return []


def view_id_for(action: dict, view_type: str):
    """Find the explicit view id for a view type in action['views'], or False."""
    for vid, vtype in action.get("views") or []:
        if vtype == view_type:
            return vid or False
    return False


def open_action(app, action_ref: str) -> None:
    """Resolve an action reference and open the appropriate window."""
    action = app.client.load_action(action_ref)
    model = action.get("res_model")
    if not model:
        app.set_status("Action has no model — not supported.")
        return
    modes = [m.strip() for m in (action.get("view_mode") or "list,form").split(",")]
    from .form_window import FormWindow
    from .list_window import ListWindow

    if "list" in modes or "tree" in modes:
        app.open_window(ListWindow(app, model, action))
    elif "form" in modes:
        app.open_window(FormWindow(app, model, None, action))
    else:
        app.set_status(f"View mode {modes} not supported.")
