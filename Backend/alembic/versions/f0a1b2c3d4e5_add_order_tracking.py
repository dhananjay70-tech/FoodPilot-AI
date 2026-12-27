"""add order tracking

Revision ID: f0a1b2c3d4e5
Revises: e9f0a1b2c3d4
"""

import sqlalchemy as sa
from alembic import op

revision = "f0a1b2c3d4e5"
down_revision = "e9f0a1b2c3d4"
branch_labels = None
depends_on = None

SCHEMA = "foodpilot"


def upgrade() -> None:
    op.create_table(
        "order_tracking",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey(f"{SCHEMA}.orders.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("dest_lat", sa.Numeric(9, 6)),
        sa.Column("dest_lng", sa.Numeric(9, 6)),
        sa.Column("partner_user_id", sa.Uuid(), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="SET NULL")),
        sa.Column("partner_name", sa.String(120)),
        sa.Column("partner_lat", sa.Numeric(9, 6)),
        sa.Column("partner_lng", sa.Numeric(9, 6)),
        sa.Column("location_updated_at", sa.DateTime(timezone=True)),
        schema=SCHEMA,
    )
    op.create_index(f"ix_{SCHEMA}_order_tracking_partner_user_id", "order_tracking",
                    ["partner_user_id"], schema=SCHEMA)
    # holds live positions: no access through Supabase's public roles
    # (the backend connects as the table owner, which RLS does not restrict)
    op.execute(f"ALTER TABLE {SCHEMA}.order_tracking ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("order_tracking", schema=SCHEMA)
