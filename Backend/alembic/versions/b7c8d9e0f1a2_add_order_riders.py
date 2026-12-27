"""add delivery riders, delivery address and step times

Additive only. The single-rider columns on order_tracking (partner_*) are no
longer used but are left in place.

Revision ID: b7c8d9e0f1a2
Revises: f0a1b2c3d4e5
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "b7c8d9e0f1a2"
down_revision = "f0a1b2c3d4e5"
branch_labels = None
depends_on = None

SCHEMA = "foodpilot"


def upgrade() -> None:
    op.add_column("order_tracking", sa.Column("delivery_address", sa.String(800)), schema=SCHEMA)
    op.add_column("order_tracking", sa.Column("step_times", JSONB), schema=SCHEMA)
    op.create_table(
        "order_riders",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey(f"{SCHEMA}.orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("partner_user_id", sa.Uuid(), sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("name", sa.String(120)),
        sa.Column("phone", sa.String(20)),
        sa.Column("vehicle_type", sa.String(40)),
        sa.Column("lat", sa.Numeric(9, 6)),
        sa.Column("lng", sa.Numeric(9, 6)),
        sa.Column("location_updated_at", sa.DateTime(timezone=True)),
        sa.Column("restaurant_ids", JSONB, nullable=False),
        sa.Column("picked_up", JSONB, nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("order_id", "partner_user_id", name="uq_order_riders_order_partner"),
        schema=SCHEMA,
    )
    for column in ("order_id", "partner_user_id"):
        op.create_index(f"ix_{SCHEMA}_order_riders_{column}", "order_riders", [column], schema=SCHEMA)
    op.execute(f"ALTER TABLE {SCHEMA}.order_riders ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("order_riders", schema=SCHEMA)
    op.drop_column("order_tracking", "step_times", schema=SCHEMA)
    op.drop_column("order_tracking", "delivery_address", schema=SCHEMA)
