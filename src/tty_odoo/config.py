"""Load and save connection profiles.

Profiles live in a TOML file (default ``~/.config/tty-odoo/config.toml``):

    [[profile]]
    name = "local"
    url = "http://localhost:8069"
    db = "odoo"
    username = "admin"
    api_key = "0123...".   # optional; empty/absent => prompt at login

An ``api_key`` (Odoo 18: Settings -> Account Security -> API Keys) is preferred
over a password, but both work as the secret when logging in.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

import tomli_w

#: Key under ``[[profile]]`` that holds the stored secret.
_SECRET_KEY = "api_key"
_FIELDS = ("name", "url", "db", "username")


@dataclass(frozen=True)
class Profile:
    """A single connection profile.

    ``secret`` is the stored password or API key. If it is empty, it must be
    prompted for at login and is not persisted.
    """

    name: str
    url: str
    db: str
    username: str
    secret: str = ""

    @property
    def has_secret(self) -> bool:
        return bool(self.secret)

    def with_secret(self, secret: str) -> "Profile":
        """Return a copy with a (temporarily) filled-in secret."""
        return replace(self, secret=secret)


def default_config_path() -> Path:
    """Path to the config file, respecting ``XDG_CONFIG_HOME``."""
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "tty-odoo" / "config.toml"


def load_profiles(path: Path | None = None) -> list[Profile]:
    """Load all profiles. A missing file yields an empty list."""
    path = path or default_config_path()
    if not path.exists():
        return []
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    profiles: list[Profile] = []
    for entry in data.get("profile", []):
        profiles.append(
            Profile(
                name=str(entry.get("name", "")),
                url=str(entry.get("url", "")),
                db=str(entry.get("db", "")),
                username=str(entry.get("username", "")),
                secret=str(entry.get(_SECRET_KEY, "")),
            )
        )
    return profiles


def save_profiles(profiles: list[Profile], path: Path | None = None) -> Path:
    """Write out the profiles. Creates the directory and sets file permissions to 0600."""
    path = path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc: dict[str, list[dict[str, str]]] = {"profile": []}
    for prof in profiles:
        entry = {key: getattr(prof, key) for key in _FIELDS}
        if prof.secret:
            entry[_SECRET_KEY] = prof.secret
        doc["profile"].append(entry)
    with path.open("wb") as fh:
        tomli_w.dump(doc, fh)
    os.chmod(path, 0o600)
    return path


def upsert_profile(
    profile: Profile,
    profiles: list[Profile] | None = None,
    path: Path | None = None,
    save_secret: bool = True,
) -> list[Profile]:
    """Add a profile or update an existing one (same ``name``) and save.

    With ``save_secret=False`` the secret is not written to disk.
    Returns the updated list.
    """
    profiles = list(profiles if profiles is not None else load_profiles(path))
    to_store = profile if save_secret else profile.with_secret("")
    for index, existing in enumerate(profiles):
        if existing.name == profile.name:
            profiles[index] = to_store
            break
    else:
        profiles.append(to_store)
    save_profiles(profiles, path)
    return profiles
