"""add coupons, cart coupon and coupon redemptions

Revision ID: e9f0a1b2c3d4
Revises: d8e9f0a1b2c3
"""

import sqlalchemy as sa
from alembic import op

revision = "e9f0a1b2c3d4"
down_revision = "d8e9f0a1b2c3"
branch_labels = None
depends_on = None

SCHEMA = "foodpilot"


def _base() -> list:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _fk(column: str, table: str, ondelete: str, **kwargs) -> sa.Column:
    return sa.Column(column, sa.Uuid(),
                     sa.ForeignKey(f"{SCHEMA}.{table}.id", ondelete=ondelete),
                     nullable=False, **kwargs)


def upgrade() -> None:
    op.create_table(
        "coupons", *_base(),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("discount_type", sa.String(10), nullable=False),
        sa.Column("value", sa.Numeric(10, 2), nullable=False),
        sa.Column("max_discount", sa.Numeric(10, 2)),
        sa.Column("min_order_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("per_user_limit", sa.Integer(), nullable=False),
        sa.Column("total_limit", sa.Integer()),
        sa.CheckConstraint("discount_type IN ('percent', 'flat')", name="ck_coupons_type"),
        sa.CheckConstraint("value > 0 AND (discount_type <> 'percent' OR value <= 100)",
                           name="ck_coupons_value"),
        sa.CheckConstraint("min_order_amount >= 0 AND per_user_limit > 0", name="ck_coupons_limits"),
        schema=SCHEMA,
    )
    op.create_table(
        "cart_coupons", *_base(),
        _fk("cart_id", "carts", "CASCADE", unique=True),
        _fk("coupon_id", "coupons", "CASCADE"),
        schema=SCHEMA,
    )
    op.create_table(
        "coupon_redemptions", *_base(),
        _fk("coupon_id", "coupons", "RESTRICT"),
        _fk("user_id", "users", "CASCADE"),
        _fk("order_id", "orders", "CASCADE", unique=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("discount_amount", sa.Numeric(10, 2), nullable=False),
        schema=SCHEMA,
    )
    for table, column in (("cart_coupons", "coupon_id"), ("coupon_redemptions", "coupon_id"),
                          ("coupon_redemptions", "user_id")):
        op.create_index(f"ix_{SCHEMA}_{table}_{column}", table, [column], schema=SCHEMA)


def downgrade() -> None:
    for table in ("coupon_redemptions", "cart_coupons", "coupons"):
        op.drop_table(table, schema=SCHEMA)
