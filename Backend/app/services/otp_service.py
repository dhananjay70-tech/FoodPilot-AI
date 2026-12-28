"""Issuing and checking emailed one-time codes."""

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.email_otp import EmailOtp

HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


class OtpError(Exception):
    def __init__(self, message: str, code: str, status: int = 400, retry_after: int | None = None):
        super().__init__(message)
        self.message, self.code, self.status, self.retry_after = message, code, status, retry_after


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(email: str, purpose: str, code: str) -> str:
    # keyed, so a leaked table cannot be searched through all million codes
    if not settings.jwt_secret:
        raise RuntimeError("JWT_SECRET is not configured")
    return hmac.new(settings.jwt_secret.encode(), f"otp|{purpose}|{email}|{code}".encode(), hashlib.sha256).hexdigest()


def _wait(until: datetime, now: datetime) -> int:
    return max(1, int((until - now).total_seconds()) + 1)


def issue(session: Session, email: str, purpose: str) -> str:
    """Store a new code (replacing earlier ones) and return it for sending."""
    # one request at a time per address, so two cannot both pass the cooldown
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"otp:{email}"})
    now = _now()
    # day-old codes are of no further use, whoever they were for
    session.execute(delete(EmailOtp).where(EmailOtp.created_at < now - DAY))
    recent = session.scalars(
        select(EmailOtp)
        .where(EmailOtp.email == email, EmailOtp.created_at > now - DAY)
        .order_by(EmailOtp.created_at.desc())
    ).all()

    cooldown = timedelta(seconds=settings.otp_resend_cooldown_seconds)
    last = next((r for r in recent if r.purpose == purpose), None)
    if last is not None and now < last.created_at + cooldown:
        wait = _wait(last.created_at + cooldown, now)
        raise OtpError(f"A code was just sent. Wait {wait} seconds to ask again.", "cooldown", 429, wait)
    this_hour = [r for r in recent if r.created_at > now - HOUR]
    for sent, limit, window in ((this_hour, settings.otp_max_sends_per_hour, HOUR),
                                (recent, settings.otp_max_sends_per_day, DAY)):
        if len(sent) >= limit:
            wait = _wait(sent[-1].created_at + window, now)
            raise OtpError("Too many codes for this email. Try again later.", "rate_limited", 429, wait)
    # one row per email sent: this protects the sending account's daily quota
    total, oldest = session.execute(
        select(func.count(), func.min(EmailOtp.created_at)).where(EmailOtp.created_at > now - DAY)).one()
    if total >= settings.otp_max_sends_per_day_total:
        raise OtpError("Too many codes requested right now. Try again later.", "rate_limited", 429,
                       _wait(oldest + DAY, now))

    session.execute(
        update(EmailOtp)
        .where(EmailOtp.email == email, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
        .values(consumed_at=now)
    )
    code = f"{secrets.randbelow(1_000_000):06d}"
    session.add(EmailOtp(
        email=email, purpose=purpose, code_hash=_hash(email, purpose, code), created_at=now,
        expires_at=now + timedelta(seconds=settings.otp_expiry_seconds),
    ))
    session.commit()
    return code


def discard(session: Session, email: str, purpose: str) -> None:
    """Forget a code that was never delivered, so it can be asked for again."""
    session.execute(delete(EmailOtp).where(
        EmailOtp.email == email, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None)))
    session.commit()


def verify(session: Session, email: str, purpose: str, code: str) -> uuid.UUID:
    """Use up the latest code if `code` matches it; returns its id."""
    row = session.scalar(
        select(EmailOtp)
        .where(EmailOtp.email == email, EmailOtp.purpose == purpose)
        .order_by(EmailOtp.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if row is None or row.consumed_at is not None or row.expires_at <= _now():
        raise OtpError("That code is invalid or has expired. Request a new one.", "expired")
    limit = settings.otp_max_attempts
    locked = OtpError("Too many wrong attempts. Request a new code.", "locked", 429)
    if row.attempts >= limit:
        raise locked
    if not hmac.compare_digest(row.code_hash, _hash(email, purpose, code)):
        row.attempts += 1
        left = limit - row.attempts
        session.commit()
        if left <= 0:
            raise locked
        raise OtpError(f"Wrong code. {left} {'attempt' if left == 1 else 'attempts'} left.", "wrong_code")
    otp_id = row.id
    row.consumed_at = _now()
    session.commit()
    return otp_id


def redeem(session: Session, email: str, purpose: str, otp_id: uuid.UUID) -> bool:
    """Spend the proof a verified code earned. True only the first time.

    Not committed here: it succeeds or fails with the change it pays for.
    """
    done = session.execute(
        update(EmailOtp)
        .where(EmailOtp.id == otp_id, EmailOtp.email == email, EmailOtp.purpose == purpose,
               EmailOtp.consumed_at.is_not(None), EmailOtp.redeemed_at.is_(None))
        .values(redeemed_at=_now())
    )
    return done.rowcount == 1
