"""User-related business logic."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User, UserProfile

EVAL_EMAIL_DOMAIN = "eval.foodpilot.local"


class DuplicateEmailError(Exception):
    pass


def get_user_by_email(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(User.email == email.lower()))


def get_user_by_id(session: Session, user_id: uuid.UUID | str) -> User | None:
    try:
        uid = user_id if isinstance(user_id, uuid.UUID) else uuid.UUID(str(user_id))
    except (ValueError, AttributeError):
        return None
    return session.get(User, uid)


def register_user(session: Session, name: str, email: str, password: str) -> User:
    """Create a user and their profile in a single transaction."""
    email = email.lower()
    if get_user_by_email(session, email) is not None:
        raise DuplicateEmailError(email)

    user = User(email=email, password_hash=hash_password(password), is_active=True)
    user.profile = UserProfile(full_name=name)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # the same address registered a moment ago
        session.rollback()
        raise DuplicateEmailError(email) from None
    session.refresh(user)
    return user


def set_password(session: Session, user: User, password: str) -> None:
    """Change the password and end every session opened before now."""
    user.password_hash = hash_password(password)
    user.password_changed_at = datetime.now(timezone.utc)
    session.commit()


def token_is_current(user: User, payload: dict) -> bool:
    """False for a token issued before the last password reset."""
    changed = user.password_changed_at
    return changed is None or payload.get("iat", 0) >= int(changed.timestamp())


def create_eval_user(
    session: Session,
    diet: str,
    allergens: list[str],
    city: str,
    budget: float | None,
) -> User:
    """Provision a fresh evaluation user with profile context.

    Eval users get a random unusable password hash — they authenticate only
    via the issued JWT, never via password login.
    """
    email = f"eval-{uuid.uuid4().hex[:16]}@{EVAL_EMAIL_DOMAIN}"
    user = User(email=email, password_hash=hash_password(uuid.uuid4().hex), is_active=True)
    user.profile = UserProfile(
        full_name="Evaluation User",
        city=city,
        diet=diet,
        allergens=list(allergens),
        budget=Decimal(str(budget)) if budget is not None else None,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def get_or_create_profile(session: Session, user: User) -> UserProfile:
    if user.profile is None:
        user.profile = UserProfile()
        session.add(user.profile)
        session.commit()
        session.refresh(user.profile)
    return user.profile
