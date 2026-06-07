"""add profile fields to athlete

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-06-01 14:00:00.000000

"""

from typing import Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("athlete", schema=None) as batch_op:
        batch_op.add_column(sa.Column("firstname", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("lastname", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("city", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("country", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("sex", sa.String(length=2), nullable=True))
        batch_op.add_column(sa.Column("weight_kg", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("athlete", schema=None) as batch_op:
        batch_op.drop_column("weight_kg")
        batch_op.drop_column("sex")
        batch_op.drop_column("country")
        batch_op.drop_column("city")
        batch_op.drop_column("lastname")
        batch_op.drop_column("firstname")
