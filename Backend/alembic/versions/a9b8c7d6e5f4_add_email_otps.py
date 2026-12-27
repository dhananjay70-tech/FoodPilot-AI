"""add email OTPs and the time a password last changed

Additive only: one new table and one nullable column on users.

Revision ID: a9b8c7d6e5f4
Revises: b7c8d9e0f1a2
"""

import sqlalchemy as sa
from alembic import op

revision = "a9b8c7d6e5f4"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None

SCHEMA = "foodpilot"


def upgrade() -> None:
    # sessions issued before this moment stop working after a password reset
    op.add_column("users", sa.Column("password_changed_at", sa.DateTime(timezone=True)), schema=SCHEMA)
    op.create_table(
        "email_otps",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("redeemed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("purpose IN ('register', 'login', 'reset')", name="ck_email_otps_purpose"),
        schema=SCHEMA,
    )
    op.create_index(f"ix_{SCHEMA}_email_otps_email_created", "email_otps", ["email", "created_at"], schema=SCHEMA)
    # only the backend reads this table; no policy means no access through the Data API
    op.execute(f"ALTER TABLE {SCHEMA}.email_otps ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("email_otps", schema=SCHEMA)
    op.drop_column("users", "password_changed_at", schema=SCHEMA)
