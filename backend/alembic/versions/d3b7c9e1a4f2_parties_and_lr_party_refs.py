"""add parties master and LR party references

Revision ID: d3b7c9e1a4f2
Revises: 9f3c1d7a2b64
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d3b7c9e1a4f2"
down_revision: Union[str, None] = "9f3c1d7a2b64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_indexes(inspector: sa.engine.reflection.Inspector, table: str) -> set[str]:
    try:
        return {index["name"] for index in inspector.get_indexes(table)}
    except sa.exc.NoSuchTableError:
        return set()


def _create_index_if_missing(name: str, table: str, columns: list[str], **kwargs) -> None:
    inspector = sa.inspect(op.get_bind())
    if name not in _existing_indexes(inspector, table):
        op.create_index(name, table, columns, **kwargs)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Some deployments already ran the application (which uses create_all as a
    # fallback) before Alembic was upgraded, so the tables/columns may exist.
    if "parties" not in set(inspector.get_table_names()):
        op.create_table(
            "parties",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("company_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("address_line_1", sa.Text(), nullable=False),
            sa.Column("address_line_2", sa.Text(), nullable=True),
            sa.Column("address_line_3", sa.Text(), nullable=True),
            sa.Column("city", sa.String(length=120), nullable=True),
            sa.Column("state", sa.String(length=120), nullable=True),
            sa.Column("pincode", sa.String(length=12), nullable=True),
            sa.Column("phone", sa.String(length=50), nullable=True),
            sa.Column("gstin", sa.String(length=20), nullable=True),
            sa.Column("email", sa.String(length=255), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("role_hint", sa.String(length=20), nullable=False, server_default="both"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_by_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )

    _create_index_if_missing(op.f("ix_parties_id"), "parties", ["id"], unique=False)
    _create_index_if_missing(op.f("ix_parties_company_id"), "parties", ["company_id"], unique=False)
    _create_index_if_missing(op.f("ix_parties_created_by_id"), "parties", ["created_by_id"], unique=False)
    _create_index_if_missing("ix_parties_company_name", "parties", ["company_id", "name"], unique=False)
    _create_index_if_missing(
        "ix_parties_company_gstin",
        "parties",
        ["company_id", "gstin"],
        unique=True,
        sqlite_where=sa.text("gstin IS NOT NULL"),
        postgresql_where=sa.text("gstin IS NOT NULL"),
    )

    inspector = sa.inspect(op.get_bind())
    lr_columns = {column["name"] for column in inspector.get_columns("lorry_receipts")}
    columns_to_add = [
        name for name in ("consignor_party_id", "consignee_party_id") if name not in lr_columns
    ]

    if columns_to_add:
        with op.batch_alter_table("lorry_receipts") as batch_op:
            for column_name in columns_to_add:
                batch_op.add_column(sa.Column(column_name, sa.Integer(), nullable=True))
            for column_name in columns_to_add:
                batch_op.create_foreign_key(
                    f"fk_lorry_receipts_{column_name}",
                    "parties",
                    [column_name],
                    ["id"],
                    ondelete="SET NULL",
                )
            for column_name in columns_to_add:
                batch_op.create_index(op.f(f"ix_lorry_receipts_{column_name}"), [column_name], unique=False)

    for column_name in ("consignor_party_id", "consignee_party_id"):
        _create_index_if_missing(
            op.f(f"ix_lorry_receipts_{column_name}"), "lorry_receipts", [column_name], unique=False
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "lorry_receipts" in tables:
        lr_columns = {column["name"] for column in inspector.get_columns("lorry_receipts")}
        lr_indexes = _existing_indexes(inspector, "lorry_receipts")

        for column_name in ("consignee_party_id", "consignor_party_id"):
            index_name = op.f(f"ix_lorry_receipts_{column_name}")
            if index_name in lr_indexes:
                op.drop_index(index_name, table_name="lorry_receipts")

        columns_to_drop = [
            name for name in ("consignee_party_id", "consignor_party_id") if name in lr_columns
        ]
        if columns_to_drop:
            with op.batch_alter_table("lorry_receipts") as batch_op:
                if bind.dialect.name != "sqlite":
                    for column_name in columns_to_drop:
                        batch_op.drop_constraint(
                            f"fk_lorry_receipts_{column_name}", type_="foreignkey"
                        )
                for column_name in columns_to_drop:
                    batch_op.drop_column(column_name)

    if "parties" in tables:
        parties_indexes = _existing_indexes(sa.inspect(op.get_bind()), "parties")
        for index_name in (
            "ix_parties_company_gstin",
            "ix_parties_company_name",
            op.f("ix_parties_created_by_id"),
            op.f("ix_parties_company_id"),
            op.f("ix_parties_id"),
        ):
            if index_name in parties_indexes:
                op.drop_index(index_name, table_name="parties")
        op.drop_table("parties")
