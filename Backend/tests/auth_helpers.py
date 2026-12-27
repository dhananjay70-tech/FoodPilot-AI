"""Shortcut for tests that only need an account: the proof /verify-otp would
have given, without sending a code. The real flow is tested in test_auth_otp."""

import uuid
from datetime import datetime, timedelta, timezone

from app.core.database import get_db
from app.core.security import create_ticket
from app.main import app
from app.models.email_otp import EmailOtp

# rows made here are removed at the end of the run (see conftest)
created_otp_ids: list[uuid.UUID] = []


def verification_token(email: str, purpose: str = "register") -> str:
    email = email.lower()
    otp_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    # the same database the app is using, including a test's private one
    sessions = app.dependency_overrides.get(get_db, get_db)()
    session = next(sessions)
    session.add(EmailOtp(id=otp_id, email=email, purpose=purpose, code_hash="0" * 64,
                         expires_at=now + timedelta(minutes=5), consumed_at=now))
    session.commit()
    sessions.close()
    created_otp_ids.append(otp_id)
    return create_ticket(purpose, email, otp_id)[0]


def register_body(name: str, email: str, password: str) -> dict:
    return {"name": name, "email": email, "password": password,
            "verification_token": verification_token(email)}
