"""allow spice_level 0 in dishes

The dataset contains 430 dishes with spice_level = 0 (mild), while the
original check constraint only allowed 1-5.

Revision ID: a1b2c3d4e5f6
Revises: 87c5e6404b44
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "87c5e6404b44"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_dishes_spice_level", "dishes", schema="foodpilot", type_="check")
    op.create_check_constraint(
        "ck_dishes_spice_level",
        "dishes",
        "spice_level BETWEEN 0 AND 5",
        schema="foodpilot",
    )


def downgrade() -> None:
    op.drop_constraint("ck_dishes_spice_level", "dishes", schema="foodpilot", type_="check")
    op.create_check_constraint(
        "ck_dishes_spice_level",
        "dishes",
        "spice_level BETWEEN 1 AND 5",
        schema="foodpilot",
    )
