"""Which network address the authentication limits count against.

Render is reproduced with its own setting: uvicorn's proxy middleware trusting
every host, so X-Forwarded-For replaces request.client. Nothing here sends
email or writes rows: sends use a refused domain, sign-ins and codes use
addresses that have no account.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.routes import auth
from app.core.config import settings
from app.main import app

AUTH = "/api/v1/auth"
EDGE = "172.70.1.1, 10.20.30.40"  # Cloudflare's edge, then Render's own hop


@pytest.fixture(autouse=True)
def gmail_only(monkeypatch):
    monkeypatch.setattr(settings, "auth_allowed_email_domains", "gmail.com")
    monkeypatch.delenv("RENDER", raising=False)


@pytest.fixture
def render(monkeypatch):
    """The app as Render runs it."""
    monkeypatch.setenv("RENDER", "true")
    return TestClient(ProxyHeadersMiddleware(app, trusted_hosts="*"))


def public(visitor: str, forged: str | None = None) -> dict:
    """The headers of a request that came through Cloudflare."""
    chain = [forged, visitor, EDGE] if forged else [visitor, EDGE]
    return {"X-Forwarded-For": ", ".join(chain), "CF-Connecting-IP": visitor}


def send(client, headers=None) -> int:
    """A code request that is counted, then refused before any email or row."""
    return client.post(f"{AUTH}/send-otp", headers=headers or {},
                       json={"email": "probe@example.org", "purpose": "register"}).status_code


def sends(client, headers_for) -> list[int]:
    """One more request than the limit allows."""
    return [send(client, headers_for(i)) for i in range(auth.SENDS_PER_IP + 1)]


LIMITED = [400] * 20 + [429]


def test_the_limits_are_unchanged():
    assert (auth.WINDOW, auth.SENDS_PER_IP, auth.CHECKS_PER_IP,
            auth.FAILED_LOGINS_PER_ACCOUNT) == (900, 20, 40, 10)


# Forged X-Forwarded-For

def test_forged_forwarded_for_does_not_reset_the_limit_on_render(render):
    assert sends(render, lambda i: public("203.0.113.10", forged=f"198.51.100.{i}")) == LIMITED


def test_forged_forwarded_for_is_ignored_from_an_untrusted_peer():
    client = TestClient(ProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1"),
                        client=("192.0.2.50", 40000))
    assert sends(client, lambda i: {"X-Forwarded-For": f"198.51.100.{i}"}) == LIMITED


def test_forged_forwarded_for_does_not_reset_wrong_password_attempts(render):
    email = f"nobody-{uuid.uuid4().hex[:12]}@example.com"

    def attempt(visitor, forged):
        return render.post(f"{AUTH}/login", headers=public(visitor, forged),
                           json={"email": email, "password": "Wrong-Passw0rd"}).status_code

    tries = [attempt("203.0.113.10", f"198.51.100.{i}")
             for i in range(auth.FAILED_LOGINS_PER_ACCOUNT + 1)]
    assert tries == [401] * 10 + [429]
    # someone else is not locked out by those guesses
    assert attempt("203.0.113.11", None) == 401


def test_forged_forwarded_for_does_not_reset_code_checks(render):
    email = f"nobody.{uuid.uuid4().hex[:12]}@gmail.com"
    tries = [render.post(f"{AUTH}/verify-otp",
                         headers=public("203.0.113.10", f"198.51.100.{i}"),
                         json={"email": email, "purpose": "login", "otp": "000000"}).status_code
             for i in range(auth.CHECKS_PER_IP + 1)]
    assert tries == [400] * 40 + [429]


# Forged CF-Connecting-IP

def test_forged_cloudflare_header_is_ignored_off_render():
    client = TestClient(app)
    assert sends(client, lambda i: {"CF-Connecting-IP": f"198.51.100.{i}"}) == LIMITED


def test_a_value_that_is_not_an_address_is_not_used_as_a_key(render):
    assert sends(render, lambda i: {"CF-Connecting-IP": f"made-up-{i}",
                                    "X-Forwarded-For": f"198.51.100.{i}"}) == LIMITED


# Trusted proxy requests

def test_visitors_through_cloudflare_are_counted_separately(render):
    assert sends(render, lambda i: public("203.0.113.10")) == LIMITED
    assert send(render, public("203.0.113.11")) == 400


def test_a_proxy_uvicorn_trusts_still_passes_the_visitor_on():
    client = TestClient(ProxyHeadersMiddleware(app, trusted_hosts="10.0.0.5"),
                        client=("10.0.0.5", 40000))
    assert sends(client, lambda i: {"X-Forwarded-For": "203.0.113.10"}) == LIMITED
    assert send(client, {"X-Forwarded-For": "203.0.113.11"}) == 400


# Direct requests that bypass the proxy

def test_direct_requests_on_render_share_one_allowance(render):
    assert sends(render, lambda i: {"X-Forwarded-For": f"198.51.100.{i}"}) == LIMITED
    # and do not use up a real visitor's
    assert send(render, public("203.0.113.10")) == 400


def test_direct_requests_without_forwarding_headers_use_the_connecting_address(render):
    first = TestClient(render.app, client=("192.0.2.50", 40000))
    second = TestClient(render.app, client=("192.0.2.51", 40000))
    assert sends(first, lambda i: {}) == LIMITED
    assert send(second) == 400
