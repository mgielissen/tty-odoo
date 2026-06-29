from pathlib import Path

import pytest

from tty_odoo.config import (
    Profile,
    default_config_path,
    load_profiles,
    save_profiles,
    upsert_profile,
)


@pytest.fixture
def cfg_path(tmp_path: Path) -> Path:
    return tmp_path / "tty-odoo" / "config.toml"


def test_load_missing_returns_empty(cfg_path: Path):
    assert load_profiles(cfg_path) == []


def test_save_then_load_roundtrip(cfg_path: Path):
    profiles = [
        Profile("local", "http://localhost:8069", "odoo", "admin", "secret-key"),
        Profile("prod", "https://erp.example.com", "main", "bot", ""),
    ]
    save_profiles(profiles, cfg_path)
    loaded = load_profiles(cfg_path)
    assert loaded == profiles


def test_save_sets_0600_permissions(cfg_path: Path):
    save_profiles([Profile("a", "u", "d", "user", "x")], cfg_path)
    assert (cfg_path.stat().st_mode & 0o777) == 0o600


def test_default_path_respects_xdg(monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", "/tmp/xdg-test")
    assert default_config_path() == Path("/tmp/xdg-test/tty-odoo/config.toml")


def test_upsert_adds_new_profile(cfg_path: Path):
    result = upsert_profile(Profile("local", "u", "d", "admin", "k"), [], cfg_path)
    assert len(result) == 1
    assert load_profiles(cfg_path)[0].name == "local"


def test_upsert_updates_existing_by_name(cfg_path: Path):
    start = [Profile("local", "old-url", "d", "admin", "k")]
    save_profiles(start, cfg_path)
    upsert_profile(Profile("local", "new-url", "d", "admin", "k2"), path=cfg_path)
    loaded = load_profiles(cfg_path)
    assert len(loaded) == 1
    assert loaded[0].url == "new-url"
    assert loaded[0].secret == "k2"


def test_upsert_without_save_secret_strips_secret(cfg_path: Path):
    upsert_profile(
        Profile("local", "u", "d", "admin", "topsecret"),
        [],
        cfg_path,
        save_secret=False,
    )
    assert load_profiles(cfg_path)[0].secret == ""


def test_profile_has_secret_and_with_secret():
    p = Profile("n", "u", "d", "user", "")
    assert not p.has_secret
    assert p.with_secret("abc").has_secret
    assert p.secret == ""  # original unchanged (frozen)
