"""Driver choice and URL translation. No database is contacted."""

import ssl

import pytest

from app.core import db_url

REMOTE = "postgresql+psycopg://user:p%40ss@db.example.com:5432/app"


@pytest.fixture
def without_libpq(monkeypatch):
    monkeypatch.setattr(db_url, "_psycopg_available", lambda: False)
    monkeypatch.setattr(db_url, "find_spec", lambda name: object())


def test_psycopg_is_kept_when_it_loads(monkeypatch):
    monkeypatch.setattr(db_url, "_psycopg_available", lambda: True)
    url, connect_args = db_url.engine_args(REMOTE + "?sslmode=require")
    assert url.drivername == "postgresql+psycopg"
    assert url.query["sslmode"] == "require"
    assert connect_args == {}


def test_other_databases_are_untouched(without_libpq):
    url, connect_args = db_url.engine_args("sqlite://")
    assert url.drivername == "sqlite" and connect_args == {}


def test_fallback_keeps_credentials_and_encrypts(without_libpq):
    url, connect_args = db_url.engine_args(REMOTE + "?sslmode=require&channel_binding=require")
    assert url.drivername == "postgresql+pg8000"
    assert (url.password, url.host, url.database) == ("p@ss", "db.example.com", "app")
    assert dict(url.query) == {}
    assert connect_args["ssl_context"].verify_mode == ssl.CERT_NONE


def test_remote_host_without_sslmode_still_uses_tls(without_libpq):
    assert "ssl_context" in db_url.engine_args(REMOTE)[1]


@pytest.mark.parametrize("suffix", ["", "?sslmode=disable"])
def test_local_server_without_tls(without_libpq, suffix):
    url = "postgresql+psycopg://user:pw@localhost:5432/app" + suffix
    assert db_url.engine_args(url)[1] == {}


def test_verify_full_checks_certificate_and_name(without_libpq):
    context = db_url.engine_args(REMOTE + "?sslmode=verify-full")[1]["ssl_context"]
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


def test_unknown_option_is_reported_not_dropped(without_libpq):
    with pytest.raises(ValueError, match="options"):
        db_url.engine_args(REMOTE + "?options=-csearch_path%3Dx")
