"""add trial and subscription fields

Revision ID: c7a1e9f4b2d3
Revises: f2b8d6a1c940
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7a1e9f4b2d3"
down_revision: Union[str, None] = "f2b8d6a1c940"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _company_columns(inspector: sa.engine.reflection.Inspector) -> set[str]:
    try:
        return {column["name"] for column in inspector.get_columns("companies")}
    except sa.exc.NoSuchTableError:
        return set()


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = _company_columns(inspector)
    if not columns:
        return

    additions = []
    if "subscription_status" not in columns:
        additions.append(
            sa.Column(
                "subscription_status",
                sa.String(length=20),
                nullable=False,
                server_default="TRIAL",
            )
        )
    if "trial_started_at" not in columns:
        additions.append(sa.Column("trial_started_at", sa.DateTime(timezone=True), nullable=True))
    if "trial_ends_at" not in columns:
        additions.append(sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True))
    if "trial_lr_limit" not in columns:
        additions.append(
            sa.Column(
                "trial_lr_limit",
                sa.Integer(),
                nullable=False,
                server_default="15",
            )
        )

    if additions:
        with op.batch_alter_table("companies") as batch_op:
            for column in additions:
                batch_op.add_column(column)

    # No automatic backfill: existing companies are left exactly as they are.
    # New columns use server defaults; trial_started_at/trial_ends_at stay NULL
    # until the company's first successful login.


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = _company_columns(inspector)
    if not columns:
        return
    with op.batch_alter_table("companies") as batch_op:
        if "trial_lr_limit" in columns:
            batch_op.drop_column("trial_lr_limit")
        if "trial_ends_at" in columns:
            batch_op.drop_column("trial_ends_at")
        if "trial_started_at" in columns:
            batch_op.drop_column("trial_started_at")
        if "subscription_status" in columns:
            batch_op.drop_column("subscription_status")
