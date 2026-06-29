"""Entrypoint: ``python -m tty_odoo`` / console-script ``tty-odoo``.

The connection is resolved in this order:
  1. env vars TTY_ODOO_URL / _DB / _USER / _SECRET (handy for scripts/tests);
  2. a connection profile from the config file (``--profile`` or the first one);
  3. otherwise: the interactive login screen.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from . import __version__, config
from .odoo_client import OdooClient


def _client_from_env() -> OdooClient | None:
    url = os.environ.get("TTY_ODOO_URL")
    db = os.environ.get("TTY_ODOO_DB")
    user = os.environ.get("TTY_ODOO_USER")
    secret = os.environ.get("TTY_ODOO_SECRET", "")
    if url and db and user:
        return OdooClient.connect(url, db, user, secret)
    return None


def _client_from_profile(cfg_path, profile_name) -> OdooClient | None:
    profiles = config.load_profiles(cfg_path)
    if not profiles:
        return None
    profile = next((p for p in profiles if p.name == profile_name), None) if profile_name else profiles[0]
    if profile and profile.has_secret:
        return OdooClient.connect(profile.url, profile.db, profile.username, profile.secret)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tty-odoo",
        description="A VT220 terminal frontend for Odoo 18.0 (view-driven, openerp-text style).",
    )
    parser.add_argument("--config", metavar="PATH", help="path to config.toml")
    parser.add_argument("--profile", metavar="NAME", help="connection profile to use")
    parser.add_argument("--version", action="version", version=f"tty-odoo {__version__}")
    args = parser.parse_args(argv)

    cfg_path = Path(args.config) if args.config else None

    from .ui.app import Application

    client = _client_from_env() or _client_from_profile(cfg_path, args.profile)
    Application(client, config_path=cfg_path, profile_name=args.profile).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
