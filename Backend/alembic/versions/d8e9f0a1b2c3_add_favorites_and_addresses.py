"""add favorites and saved delivery addresses

Additive only: two new tables, no change to existing data.

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
Create Date: 2026-12-26

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d8e9f0a1b2c3"
down_revision: Union[str, Sequence[str], None] = "c7d8e9f0a1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "foodpilot"


def _common() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _ref(column: str, table: str, **kw) -> sa.Column:
    return sa.Column(column, sa.Uuid(),
                     sa.ForeignKey(f"{SCHEMA}.{table}.id", ondelete="CASCADE"), **kw)


def upgrade() -> None:
    op.create_table(
        "favorites",
        *_common(),
        _ref("user_id", "users", nullable=False),
        _ref("restaurant_id", "restaurants"),
        _ref("dish_id", "dishes"),
        sa.CheckConstraint("(restaurant_id IS NULL) <> (dish_id IS NULL)", name="ck_favorites_one_target"),
        sa.UniqueConstraint("user_id", "restaurant_id", name="uq_favorites_user_restaurant"),
        sa.UniqueConstraint("user_id", "dish_id", name="uq_favorites_user_dish"),
        schema=SCHEMA,
    )
    op.create_index("ix_foodpilot_favorites_restaurant_id", "favorites", ["restaurant_id"], schema=SCHEMA)
    op.create_index("ix_foodpilot_favorites_dish_id", "favorites", ["dish_id"], schema=SCHEMA)

    op.create_table(
        "user_addresses",
        *_common(),
        _ref("user_id", "users", nullable=False),
        sa.Column("label", sa.String(40), nullable=False),
        sa.Column("address_line", sa.String(500), nullable=False),
        sa.Column("locality", sa.String(120)),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema=SCHEMA,
    )
    op.create_index("ix_foodpilot_user_addresses_user_id", "user_addresses", ["user_id"], schema=SCHEMA)
    op.create_index("uq_user_addresses_default", "user_addresses", ["user_id"], unique=True,
                    postgresql_where=sa.text("is_default"), schema=SCHEMA)


def downgrade() -> None:
    op.drop_table("user_addresses", schema=SCHEMA)
    op.drop_table("favorites", schema=SCHEMA)
