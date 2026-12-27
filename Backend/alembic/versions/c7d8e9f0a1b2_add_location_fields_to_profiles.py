"""add location fields to user_profiles

p11: GPS/manual location support — locality label plus optional precise
coordinates used for distance-based ETA estimates.

Revision ID: c7d8e9f0a1b2
Revises: ba31b4a7f8b0
Create Date: 2026-12-25

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7d8e9f0a1b2"
down_revision: Union[str, Sequence[str], None] = "ba31b4a7f8b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("user_profiles", sa.Column("locality", sa.String(120), nullable=True), schema="foodpilot")
    op.add_column("user_profiles", sa.Column("latitude", sa.Numeric(9, 6), nullable=True), schema="foodpilot")
    op.add_column("user_profiles", sa.Column("longitude", sa.Numeric(9, 6), nullable=True), schema="foodpilot")


def downgrade() -> None:
    op.drop_column("user_profiles", "longitude", schema="foodpilot")
    op.drop_column("user_profiles", "latitude", schema="foodpilot")
    op.drop_column("user_profiles", "locality", schema="foodpilot")
