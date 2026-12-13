"""initial schema

Revision ID: b445f47443c3
Revises: 
Create Date: 2026-11-26 09:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b445f47443c3'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=False),
        sa.Column("gstin", sa.String(length=20), nullable=True),
        sa.Column("lr_prefix", sa.String(length=20), nullable=False, server_default="LR"),
        sa.Column("next_lr_sequence", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("terms_conditions", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_companies_id"), "companies", ["id"], unique=False)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False, server_default="employee"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_company_email"), "users", ["company_id", "email"], unique=True)
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=False)
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)

    op.create_table(
        "lorry_receipts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lr_number", sa.String(length=50), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=False),
        sa.Column("payment_type", sa.String(length=20), nullable=False),
        sa.Column("gst_invoice_number", sa.String(length=100), nullable=True),
        sa.Column("consignor_name", sa.String(length=255), nullable=False),
        sa.Column("consignor_address", sa.Text(), nullable=False),
        sa.Column("consignor_phone", sa.String(length=50), nullable=False),
        sa.Column("consignor_gstin", sa.String(length=20), nullable=True),
        sa.Column("consignee_name", sa.String(length=255), nullable=False),
        sa.Column("consignee_address", sa.Text(), nullable=False),
        sa.Column("consignee_phone", sa.String(length=50), nullable=False),
        sa.Column("consignee_gstin", sa.String(length=20), nullable=True),
        sa.Column("origin", sa.String(length=255), nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=False),
        sa.Column("vehicle_number", sa.String(length=50), nullable=False),
        sa.Column("driver_name", sa.String(length=255), nullable=True),
        sa.Column("driver_phone", sa.String(length=50), nullable=True),
        sa.Column("goods_description", sa.Text(), nullable=False),
        sa.Column("packages_count", sa.Integer(), nullable=False),
        sa.Column("actual_weight", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("charged_weight", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("freight_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("additional_charges", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("is_draft", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="Booked"),
        sa.Column("tracking_token", sa.String(length=100), nullable=True),
        sa.Column("estimated_delivery_date", sa.Date(), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lorry_receipts_company_lr_number"), "lorry_receipts", ["company_id", "lr_number"], unique=True)
    op.create_index(op.f("ix_lorry_receipts_created_at"), "lorry_receipts", ["created_at"], unique=False)
    op.create_index(op.f("ix_lorry_receipts_id"), "lorry_receipts", ["id"], unique=False)
    op.create_index(op.f("ix_lorry_receipts_lr_number"), "lorry_receipts", ["lr_number"], unique=False)
    op.create_index(op.f("ix_lorry_receipts_status"), "lorry_receipts", ["status"], unique=False)
    op.create_index(op.f("ix_lorry_receipts_tracking_token"), "lorry_receipts", ["tracking_token"], unique=True)

    op.create_table(
        "shipment_status_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lorry_receipt_id", sa.Integer(), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["lorry_receipt_id"], ["lorry_receipts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shipment_status_history_created_at"), "shipment_status_history", ["created_at"], unique=False)
    op.create_index(op.f("ix_shipment_status_history_id"), "shipment_status_history", ["id"], unique=False)
    op.create_index(
        op.f("ix_shipment_status_history_lr_created"),
        "shipment_status_history",
        ["lorry_receipt_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.String(length=100), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_logs_id"), "audit_logs", ["id"], unique=False)
    op.create_index(op.f("ix_audit_logs_user_id"), "audit_logs", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_audit_logs_user_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_id"), table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index(op.f("ix_shipment_status_history_lr_created"), table_name="shipment_status_history")
    op.drop_index(op.f("ix_shipment_status_history_id"), table_name="shipment_status_history")
    op.drop_index(op.f("ix_shipment_status_history_created_at"), table_name="shipment_status_history")
    op.drop_table("shipment_status_history")
    op.drop_index(op.f("ix_lorry_receipts_tracking_token"), table_name="lorry_receipts")
    op.drop_index(op.f("ix_lorry_receipts_status"), table_name="lorry_receipts")
    op.drop_index(op.f("ix_lorry_receipts_lr_number"), table_name="lorry_receipts")
    op.drop_index(op.f("ix_lorry_receipts_id"), table_name="lorry_receipts")
    op.drop_index(op.f("ix_lorry_receipts_created_at"), table_name="lorry_receipts")
    op.drop_index(op.f("ix_lorry_receipts_company_lr_number"), table_name="lorry_receipts")
    op.drop_table("lorry_receipts")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_index(op.f("ix_users_company_email"), table_name="users")
    op.drop_table("users")
    op.drop_index(op.f("ix_companies_id"), table_name="companies")
    op.drop_table("companies")
