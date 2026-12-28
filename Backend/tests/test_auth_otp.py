"""Emailed codes: sign-up, passwordless sign-in and password reset.

Runs against the configured database with email sending replaced by an
in-memory outbox (see conftest). Every address is unique to this run and its
rows are removed afterwards.
"""

import base64
import json
import re
import smtplib
import time
import uuid
from datetime import datetime, timedelta, timezone
from email import message_from_bytes, policy
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.rate_limit import limiter
from app.main import app
from app.models.email_otp import EmailOtp
from app.models.user import User
from app.services import email_service

PASSWORD = "TestPassw0rd!"
NEW_PASSWORD = "An0ther-Passw0rd"
AUTH = "/api/v1/auth"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture
def address():
    """Factory for unused Gmail addresses; their codes and users are removed."""
    made: list[str] = []

    def _new() -> str:
        made.append(f"otptest.{uuid.uuid4().hex[:14]}@gmail.com")
        return made[-1]

    yield _new
    with SessionLocal() as session:
        session.execute(delete(EmailOtp).where(EmailOtp.email.in_(made)))
        for user in session.scalars(select(User).where(User.email.in_(made))):
            session.delete(user)
        session.commit()


def post(client, path, **body):
    return client.post(f"{AUTH}/{path}", json=body)


def code_in(outbox) -> str:
    return re.search(r"\b(\d{6})\b", outbox[-1]["text"]).group(1)


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def age_codes(email: str, **back) -> None:
    """Move an address's codes into the past instead of waiting."""
    step = timedelta(**back)
    with SessionLocal() as session:
        session.execute(update(EmailOtp).where(EmailOtp.email == email).values(
            created_at=EmailOtp.created_at - step, expires_at=EmailOtp.expires_at - step))
        session.commit()


def sign_up(client, outbox, email, password=PASSWORD, name="Otp User"):
    assert post(client, "send-otp", email=email, purpose="register").status_code == 200
    verified = post(client, "verify-otp", email=email, purpose="register", otp=code_in(outbox))
    assert verified.status_code == 200, verified.text
    ticket = verified.json()["verification_token"]
    created = post(client, "register", name=name, email=email, password=password,
                   confirm_password=password, verification_token=ticket)
    assert created.status_code == 201, created.text
    return created.json(), ticket


def sign_in(client, email, password=PASSWORD):
    return post(client, "login", email=email, password=password)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ---------- creating an account ----------

def test_sign_up_then_sign_in_with_password(client, outbox, address):
    email = address()
    user, _ = sign_up(client, outbox, email.upper())  # typed in capitals
    assert user["email"] == email and user["profile"]["full_name"] == "Otp User"
    assert outbox[0]["to"] == email and "sign-up code" in outbox[0]["subject"]
    token = sign_in(client, email).json()["access_token"]
    assert client.get(f"{AUTH}/me", headers=bearer(token)).json()["email"] == email


def test_register_needs_the_proof_and_it_works_once(client, outbox, address):
    email, other = address(), address()
    body = {"name": "A", "email": email, "password": PASSWORD}
    assert post(client, "register", **body).status_code == 403
    assert post(client, "register", **body, verification_token="nonsense").status_code == 403

    post(client, "send-otp", email=email, purpose="register")
    ticket = post(client, "verify-otp", email=email, purpose="register", otp=code_in(outbox)).json()["verification_token"]
    # someone else's proof, and a proof used as a sign-in token
    assert post(client, "register", **{**body, "email": other}, verification_token=ticket).status_code == 403
    assert client.get(f"{AUTH}/me", headers=bearer(ticket)).status_code == 401
    assert post(client, "register", **body, verification_token=ticket).status_code == 201
    assert post(client, "register", **body, verification_token=ticket).status_code == 403


def test_only_the_hash_of_a_code_is_stored(client, outbox, address):
    email = address()
    post(client, "send-otp", email=email, purpose="register")
    with SessionLocal() as session:
        row = session.scalar(select(EmailOtp).where(EmailOtp.email == email))
    assert len(row.code_hash) == 64 and code_in(outbox) not in row.code_hash
    assert timedelta(minutes=4) < row.expires_at - row.created_at <= timedelta(minutes=5)


def test_existing_account_gets_a_notice_not_a_code(client, outbox, address):
    email = address()
    sign_up(client, outbox, email)
    age_codes(email, seconds=61)
    again = post(client, "send-otp", email=email, purpose="register")
    fresh = post(client, "send-otp", email=address(), purpose="register")
    assert again.json() == fresh.json()
    notice = outbox[-2]
    assert notice["to"] == email and "already have" in notice["subject"]
    assert not re.search(r"\b\d{6}\b", notice["text"])


def test_only_gmail_may_register(client, outbox):
    refused = post(client, "send-otp", email="someone@example.com", purpose="register")
    assert refused.status_code == 400 and "Gmail" in refused.json()["detail"]["message"]
    assert not outbox


@pytest.mark.parametrize("password", ["short", "x" * 73, "é" * 40])
def test_unusable_passwords_are_refused(client, password):
    resp = post(client, "register", name="A", email="a@gmail.com", password=password, verification_token="x")
    assert resp.status_code == 422


def test_passwords_must_match(client):
    resp = post(client, "register", name="A", email="a@gmail.com", password=PASSWORD,
                confirm_password=NEW_PASSWORD, verification_token="x")
    assert resp.status_code == 422


# ---------- signing in with a code ----------

def test_sign_in_with_a_code(client, outbox, address):
    email = address()
    user, _ = sign_up(client, outbox, email)
    assert post(client, "send-otp", email=email, purpose="login").status_code == 200
    assert "sign-in code" in outbox[-1]["subject"]
    signed = post(client, "verify-otp", email=email, purpose="login", otp=code_in(outbox))
    assert signed.status_code == 200, signed.text
    assert client.get(f"{AUTH}/me", headers=bearer(signed.json()["access_token"])).json()["id"] == user["id"]
    # one use only
    assert post(client, "verify-otp", email=email, purpose="login", otp=code_in(outbox)).status_code == 400


def test_unknown_address_looks_the_same_and_gets_no_code(client, outbox, address):
    known = address()
    sign_up(client, outbox, known)
    unknown = address()
    for path, extra in (("send-otp", {"purpose": "login"}), ("forgot-password", {})):
        sent_before = len(outbox)
        a = post(client, path, email=known, **extra)
        b = post(client, path, email=unknown, **extra)
        assert (a.status_code, a.json()) == (b.status_code, b.json())
        sent = outbox[sent_before:]
        assert [m["to"] for m in sent] == [known, unknown]
        assert re.search(r"\b\d{6}\b", sent[0]["text"])
        assert "no active account" in sent[1]["text"] and not re.search(r"\b\d{6}\b", sent[1]["text"])
        # the cooldown applies to both
        assert post(client, path, email=unknown, **extra).status_code == 429


# ---------- wrong, old and repeated codes ----------

def test_five_wrong_codes_lock_the_code(client, outbox, address):
    email = address()
    post(client, "send-otp", email=email, purpose="register")
    code = code_in(outbox)
    check = lambda otp: post(client, "verify-otp", email=email, purpose="register", otp=otp)  # noqa: E731
    first = check(wrong(code))
    assert first.status_code == 400 and "4 attempts left" in first.json()["detail"]["message"]
    for _ in range(3):
        assert check(wrong(code)).status_code == 400
    assert check(wrong(code)).status_code == 429
    locked = check(code)
    assert locked.status_code == 429 and locked.json()["detail"]["code"] == "locked"


def test_an_expired_code_is_refused(client, outbox, address):
    email = address()
    post(client, "send-otp", email=email, purpose="register")
    age_codes(email, minutes=6)
    resp = post(client, "verify-otp", email=email, purpose="register", otp=code_in(outbox))
    assert resp.status_code == 400 and resp.json()["detail"]["code"] == "expired"


def test_resend_waits_a_minute_and_replaces_the_code(client, outbox, address):
    email = address()
    assert post(client, "send-otp", email=email, purpose="register").status_code == 200
    old = code_in(outbox)
    early = post(client, "send-otp", email=email, purpose="register")
    assert early.status_code == 429 and early.json()["detail"]["code"] == "cooldown"
    assert 0 < early.json()["detail"]["retry_after"] <= 61 and early.headers["retry-after"]
    age_codes(email, seconds=61)
    assert post(client, "send-otp", email=email, purpose="register").status_code == 200
    new = code_in(outbox)
    if new != old:
        assert post(client, "verify-otp", email=email, purpose="register", otp=old).status_code == 400
    assert post(client, "verify-otp", email=email, purpose="register", otp=new).status_code == 200


def test_hourly_limit_per_address(client, address, monkeypatch):
    monkeypatch.setattr(settings, "otp_max_sends_per_hour", 2)
    email = address()
    for _ in range(2):
        assert post(client, "send-otp", email=email, purpose="register").status_code == 200
        age_codes(email, seconds=61)
    over = post(client, "send-otp", email=email, purpose="register")
    assert over.status_code == 429 and over.json()["detail"]["code"] == "rate_limited"


def test_request_limit_per_network_address(client, address, monkeypatch):
    from app.api.routes import auth
    monkeypatch.setattr(auth, "SENDS_PER_IP", 2)
    for _ in range(2):
        assert post(client, "forgot-password", email=address()).status_code == 200
    assert post(client, "forgot-password", email=address()).status_code == 429


def test_a_code_only_works_for_its_own_purpose(client, outbox, address):
    email = address()
    sign_up(client, outbox, email)
    post(client, "send-otp", email=email, purpose="login")
    code = code_in(outbox)
    assert post(client, "verify-reset-otp", email=email, otp=code).status_code == 400
    assert post(client, "verify-otp", email=email, purpose="register", otp=code).status_code == 400


def test_badly_formed_codes_are_rejected(client):
    for otp in ("12345", "1234567", "abcdef"):
        assert post(client, "verify-otp", email="a@gmail.com", otp=otp).status_code == 422


# ---------- forgotten passwords ----------

def test_password_reset(client, outbox, address):
    email = address()
    sign_up(client, outbox, email)
    old_session = sign_in(client, email).json()["access_token"]
    time.sleep(1.1)  # token times are whole seconds

    assert post(client, "forgot-password", email=email).status_code == 200
    assert "reset" in outbox[-1]["subject"]
    ticket = post(client, "verify-reset-otp", email=email, otp=code_in(outbox)).json()["reset_token"]
    assert client.get(f"{AUTH}/me", headers=bearer(ticket)).status_code == 401
    done = post(client, "reset-password", reset_token=ticket, password=NEW_PASSWORD, confirm_password=NEW_PASSWORD)
    assert done.status_code == 200, done.text

    assert sign_in(client, email, PASSWORD).status_code == 401
    new_session = sign_in(client, email, NEW_PASSWORD).json()["access_token"]
    assert client.get(f"{AUTH}/me", headers=bearer(new_session)).status_code == 200
    # sessions from before the reset are over, and the ticket is spent
    assert client.get(f"{AUTH}/me", headers=bearer(old_session)).status_code == 401
    assert post(client, "reset-password", reset_token=ticket, password=PASSWORD).status_code == 400


def test_reset_needs_a_real_ticket(client, outbox, address):
    email = address()
    _, sign_up_ticket = sign_up(client, outbox, email)
    access = sign_in(client, email).json()["access_token"]
    for token in ("nonsense", access, sign_up_ticket):
        assert post(client, "reset-password", reset_token=token, password=NEW_PASSWORD).status_code == 400


# ---------- password guessing ----------

def test_repeated_wrong_passwords_are_slowed(client, outbox, address):
    email = address()
    sign_up(client, outbox, email)
    for _ in range(10):
        assert sign_in(client, email, "wrong-password").status_code == 401
    assert sign_in(client, email).status_code == 429


# ---------- sending the email ----------

def test_email_not_set_up(client, address, monkeypatch):
    monkeypatch.setattr(settings, "gmail_app_password", "")
    for path in ("send-otp", "forgot-password"):
        resp = post(client, path, email=address())
        assert resp.status_code == 503, resp.text


def test_failed_send_can_be_retried_at_once(client, address, monkeypatch):
    def fail(*_):
        raise email_service.EmailError("down")

    working = email_service.send_email
    monkeypatch.setattr(email_service, "send_email", fail)
    email = address()
    assert post(client, "send-otp", email=email, purpose="register").status_code == 502
    monkeypatch.setattr(email_service, "send_email", working)
    assert post(client, "send-otp", email=email, purpose="register").status_code == 200


class _FakeSMTP:
    log: list = []

    def __init__(self, host, port, timeout):
        self.log.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context):
        self.log.append(("starttls", context.verify_mode.name))

    def login(self, user, password):
        self.log.append(("login", user, password))

    def send_message(self, message):
        self.log.append(("send", message["To"], message.get_body(("html",)).get_content()))


def test_gmail_smtp_uses_starttls_and_the_app_password(monkeypatch):
    monkeypatch.undo()  # put the real send_email back (the outbox replaced it)
    _FakeSMTP.log = []
    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)
    monkeypatch.setattr(settings, "gmail_address", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_app_password", "abcd efgh ijkl mnop")
    monkeypatch.setattr(settings, "gmail_refresh_token", "")  # even if .env has one
    email_service.send_otp("to@gmail.com", "123456", "login")
    assert _FakeSMTP.log[:3] == [
        ("connect", "smtp.gmail.com", 587),
        ("starttls", "CERT_REQUIRED"),
        ("login", "sender@gmail.com", "abcdefghijklmnop"),
    ]
    assert _FakeSMTP.log[3][1] == "to@gmail.com" and "123456" in _FakeSMTP.log[3][2]


def _gmail_api(monkeypatch, handler):
    """The real send_email with Gmail API credentials and a fake Google."""
    monkeypatch.undo()
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(smtplib, "SMTP", None)  # SMTP must not be touched
    for name, value in (("gmail_address", "sender@gmail.com"), ("gmail_app_password", ""),
                        ("gmail_client_id", "test-client-id"),
                        ("gmail_client_secret", "test-client-secret"),
                        ("gmail_refresh_token", "test-refresh-token")):
        monkeypatch.setattr(settings, name, value)


def test_gmail_api_sends_over_https_when_configured(monkeypatch):
    seen = []

    def google(request):
        seen.append(request)
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "at"})
        return httpx.Response(200, json={"id": "1"})

    _gmail_api(monkeypatch, google)
    assert email_service.is_configured()
    email_service.send_otp("to@gmail.com", "123456", "register")

    token, send = seen
    assert parse_qs(token.content.decode())["grant_type"] == ["refresh_token"]
    assert str(send.url) == email_service.GMAIL_SEND_URL
    assert send.headers["authorization"] == "Bearer at"
    sent = message_from_bytes(base64.urlsafe_b64decode(json.loads(send.content)["raw"]),
                              policy=policy.default)
    assert sent["To"] == "to@gmail.com" and "sender@gmail.com" in sent["From"]
    assert "123456" in sent.get_body(("plain",)).get_content()


def test_gmail_api_failure_is_an_email_error_without_secrets_in_the_log(monkeypatch, caplog):
    _gmail_api(monkeypatch, lambda request: httpx.Response(
        400, json={"error": "invalid_grant", "error_description": "for sender@gmail.com"}))
    with pytest.raises(email_service.EmailError):
        email_service.send_otp("to@gmail.com", "123456", "register")
    assert "invalid_grant" in caplog.text
    for secret in ("sender@gmail.com", "to@gmail.com", "123456",
                   "test-client-secret", "test-refresh-token"):
        assert secret not in caplog.text.split("Email could not be sent:")[1]


def _refused(request):
    return httpx.Response(401, json={"error": "invalid_client"})


def test_smtp_is_the_fallback_when_the_gmail_api_fails(monkeypatch):
    _gmail_api(monkeypatch, _refused)
    _FakeSMTP.log = []
    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)
    monkeypatch.setattr(settings, "gmail_app_password", "abcd efgh ijkl mnop")
    email_service.send_otp("to@gmail.com", "123456", "register")
    assert _FakeSMTP.log[-1][:2] == ("send", "to@gmail.com")


def test_no_success_when_the_api_and_smtp_both_fail(monkeypatch):
    def blocked(*_, **__):
        raise TimeoutError("port blocked")

    _gmail_api(monkeypatch, _refused)
    monkeypatch.setattr(smtplib, "SMTP", blocked)
    monkeypatch.setattr(settings, "gmail_app_password", "abcd efgh ijkl mnop")
    with pytest.raises(email_service.EmailError):
        email_service.send_otp("to@gmail.com", "123456", "register")


def test_sign_up_answers_502_and_keeps_no_code_when_gmail_refuses(client, address, monkeypatch):
    _gmail_api(monkeypatch, _refused)
    email = address()
    resp = post(client, "send-otp", email=email, purpose="register")
    assert (resp.status_code, resp.json()["detail"]["code"]) == (502, "email_failed")
    with SessionLocal() as session:
        assert session.scalars(select(EmailOtp).where(EmailOtp.email == email)).all() == []


# ---------- who receives a code ----------

class _EnvelopeSMTP(smtplib.SMTP):
    """smtplib's own send_message, stopped at the envelope: (MAIL FROM, RCPT TO, mail)."""

    sent: list = []

    def __init__(self, host, port, timeout):
        super().__init__()  # no host: nothing is connected

    def __exit__(self, *_):
        return False

    def ehlo_or_helo_if_needed(self):
        pass  # no server to greet

    def starttls(self, context):
        pass

    def login(self, user, password):
        pass

    def sendmail(self, from_addr, to_addrs, msg, mail_options=(), rcpt_options=()):
        self.sent.append((from_addr, list(to_addrs), message_from_bytes(msg, policy=policy.default)))
        return {}


@pytest.fixture
def smtp(monkeypatch):
    """The real send_email over a fake Gmail SMTP server."""
    monkeypatch.undo()
    _EnvelopeSMTP.sent = []
    monkeypatch.setattr(smtplib, "SMTP", _EnvelopeSMTP)
    monkeypatch.setattr(settings, "gmail_address", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_app_password", "not-a-real-password")
    monkeypatch.setattr(settings, "gmail_refresh_token", "")
    monkeypatch.setattr(settings, "otp_max_sends_per_day_total", 1_000_000)
    return _EnvelopeSMTP.sent


def delivered_code(smtp, to: str) -> str:
    """The code in the latest mail, which must have gone from the sender to `to` alone."""
    from_addr, to_addrs, message = smtp[-1]
    assert (from_addr, to_addrs, message["To"]) == ("sender@gmail.com", [to], to)
    return re.search(r"\b(\d{6})\b", message.get_body(("plain",)).get_content()).group(1)


def test_two_people_each_get_their_own_codes(client, smtp, address):
    people = [address(), address()]

    def check(path, email, otp, **extra):
        return post(client, path, email=email, otp=otp, **extra)

    # sign-up, then a resend: each code goes only to the address that asked
    codes = {}
    for email in people:
        assert post(client, "send-otp", email=f"  {email.upper()} ", purpose="register").status_code == 200
        delivered_code(smtp, email)
        age_codes(email, seconds=61)
        assert post(client, "send-otp", email=email, purpose="register").status_code == 200
        codes[email] = delivered_code(smtp, email)
    first, second = people
    if codes[first] != codes[second]:
        assert check("verify-otp", second, codes[first], purpose="register").status_code == 400
    for email in people:
        verified = check("verify-otp", email, codes[email], purpose="register")
        assert verified.status_code == 200, verified.text
        assert post(client, "register", name="Otp User", email=email, password=PASSWORD,
                    verification_token=verified.json()["verification_token"]).status_code == 201

    # sign-in and reset codes are addressed the same way
    for email in people:
        assert post(client, "send-otp", email=email, purpose="login").status_code == 200
        assert check("verify-otp", email, delivered_code(smtp, email), purpose="login").status_code == 200
        assert post(client, "forgot-password", email=email).status_code == 200
        assert check("verify-reset-otp", email, delivered_code(smtp, email)).status_code == 200


@pytest.mark.parametrize("has_account", [True, False])
@pytest.mark.parametrize("path,purpose", [("send-otp", "login"), ("forgot-password", "reset")])
def test_failed_sign_in_and_reset_emails_are_not_reported_as_sent(
        client, outbox, address, monkeypatch, path, purpose, has_account):
    email = address()
    if has_account:
        sign_up(client, outbox, email)

    def fail(*_):
        raise email_service.EmailError("down")

    working = email_service.send_email
    monkeypatch.setattr(email_service, "send_email", fail)
    resp = post(client, path, email=email)
    assert (resp.status_code, resp.json()["detail"]["code"]) == (502, "email_failed")
    with SessionLocal() as session:
        assert session.scalar(select(EmailOtp).where(EmailOtp.email == email, EmailOtp.purpose == purpose)) is None
    # nothing was sent, so asking again is not held back by the cooldown
    monkeypatch.setattr(email_service, "send_email", working)
    assert post(client, path, email=email).status_code == 200


# ---------- enumeration and abuse ----------

def test_known_and_unknown_addresses_are_answered_alike(client, outbox, address, monkeypatch):
    monkeypatch.setattr(settings, "otp_max_sends_per_day", 4)
    known, unknown = address(), address()
    sign_up(client, outbox, known)
    age_codes(known, days=2)  # start both with a clean allowance

    def answers(email, path, **extra):
        limiter.clear()  # the per-network limit is not under test here
        seen = []
        def ask(endpoint=path, **body):
            r = post(client, endpoint, email=email, **body)
            detail = r.json().get("detail") or r.json()
            detail.pop("retry_after", None)
            if detail.get("code") == "cooldown":
                detail.pop("message")  # it counts down the seconds
            seen.append((r.status_code, detail))
        ask(**extra)                                                  # sent
        ask(**extra)                                                  # cooldown
        check = "verify-otp" if path == "send-otp" else "verify-reset-otp"
        sent_codes = [c for m in outbox if m["to"] == email for c in re.findall(r"\b\d{6}\b", m["text"])]
        guess = next(g for g in ("000000", "111111") if g not in sent_codes)
        ask(check, otp=guess, **extra)                                # wrong code
        for _ in range(3):
            age_codes(email, seconds=61)
            ask(**extra)
        age_codes(email, seconds=61)
        ask(**extra)                                                  # daily cap
        return seen

    for path, extra in (("send-otp", {"purpose": "login"}), ("forgot-password", {})):
        a, b = answers(known, path, **extra), answers(unknown, path, **extra)
        assert a == b
        assert [status for status, _ in a] == [200, 429, 400, 200, 200, 200, 429]
        for email in (known, unknown):
            age_codes(email, days=2)


def test_one_address_has_a_daily_cap(client, address, monkeypatch):
    monkeypatch.setattr(settings, "otp_max_sends_per_day", 2)
    email = address()
    for _ in range(2):
        assert post(client, "send-otp", email=email, purpose="login").status_code == 200
        age_codes(email, hours=2)  # outside the cooldown and the hourly count
    over = post(client, "forgot-password", email=email)
    assert over.status_code == 429 and over.json()["detail"]["code"] == "rate_limited"
    assert over.json()["detail"]["retry_after"] > 3600


def test_all_addresses_together_have_a_daily_cap(client, outbox, address, monkeypatch):
    with SessionLocal() as session:
        today = session.scalar(select(func.count()).select_from(EmailOtp).where(
            EmailOtp.created_at > datetime.now(timezone.utc) - timedelta(days=1)))
    monkeypatch.setattr(settings, "otp_max_sends_per_day_total", today + 1)
    assert post(client, "send-otp", email=address(), purpose="register").status_code == 200
    over = post(client, "forgot-password", email=address())
    assert over.status_code == 429 and over.json()["detail"]["code"] == "rate_limited"
    assert len(outbox) == 1


def test_one_network_address_has_a_daily_cap(client, outbox, address, monkeypatch):
    from app.api.routes import auth
    monkeypatch.setattr(auth, "SENDS_PER_IP_DAY", 2)
    for _ in range(2):
        assert post(client, "forgot-password", email=address()).status_code == 200
    over = post(client, "send-otp", email=address(), purpose="register")
    assert over.status_code == 429 and over.json()["detail"]["retry_after"] > auth.WINDOW
    assert len(outbox) == 2
