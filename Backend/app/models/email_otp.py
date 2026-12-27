from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import FOOTPILOT_SCHEMA


class EmailOtp(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One emailed code. Only its keyed hash is stored."""

    __tablename__ = "email_otps"
    __table_args__ = (
        CheckConstraint("purpose IN ('register', 'login', 'reset')", name="ck_email_otps_purpose"),
        Index(f"ix_{FOOTPILOT_SCHEMA}_email_otps_email_created", "email", "created_at"),
        {"schema": FOOTPILOT_SCHEMA},
    )

    email: Mapped[str] = mapped_column(String(255), nullable=False)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0", nullable=False)
    # the code can no longer be entered: used, or replaced by a newer one
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # the proof it earned was spent on an account or a password
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
