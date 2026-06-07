"""add purpose and pacing to plan_day

Revision ID: a1b2c3d4e5f6
Revises: 3febe7859c14
Create Date: 2026-06-01 13:00:00.000000

"""

from typing import Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "3febe7859c14"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("plan_day", schema=None) as batch_op:
        batch_op.add_column(sa.Column("purpose", sa.Text(), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("pacing", sa.String(length=200), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("plan_day", schema=None) as batch_op:
        batch_op.drop_column("pacing")
        batch_op.drop_column("purpose")
