"""add before and after values to audit logs

Revision ID: f2b8d6a1c940
Revises: d3b7c9e1a4f2
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2b8d6a1c940"
down_revision: Union[str, None] = "d3b7c9e1a4f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _audit_columns(inspector: sa.engine.reflection.Inspector) -> set[str]:
    try:
        return {column["name"] for column in inspector.get_columns("audit_logs")}
    except sa.exc.NoSuchTableError:
        return set()


def upgrade() -> None:
    columns = _audit_columns(sa.inspect(op.get_bind()))
    with op.batch_alter_table("audit_logs") as batch_op:
        if "before_values" not in columns:
            batch_op.add_column(sa.Column("before_values", sa.JSON(), nullable=True))
        if "after_values" not in columns:
            batch_op.add_column(sa.Column("after_values", sa.JSON(), nullable=True))


def downgrade() -> None:
    columns = _audit_columns(sa.inspect(op.get_bind()))
    with op.batch_alter_table("audit_logs") as batch_op:
        if "after_values" in columns:
            batch_op.drop_column("after_values")
        if "before_values" in columns:
            batch_op.drop_column("before_values")
