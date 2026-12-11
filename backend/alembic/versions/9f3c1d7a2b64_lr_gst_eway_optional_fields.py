"""add eway bill, declared goods value and gst paid by; relax contact/vehicle

Revision ID: 9f3c1d7a2b64
Revises: b445f47443c3
Create Date: 2026-12-10 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9f3c1d7a2b64'
down_revision: Union[str, None] = 'b445f47443c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("lorry_receipts") as batch_op:
        batch_op.add_column(sa.Column("eway_bill_number", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("declared_goods_value", sa.Numeric(precision=12, scale=2), nullable=True))
        batch_op.add_column(
            sa.Column("gst_paid_by", sa.String(length=20), nullable=False, server_default="Consignee")
        )
        batch_op.alter_column("consignor_phone", existing_type=sa.String(length=50), nullable=True)
        batch_op.alter_column("consignee_phone", existing_type=sa.String(length=50), nullable=True)
        batch_op.alter_column("vehicle_number", existing_type=sa.String(length=50), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("lorry_receipts") as batch_op:
        batch_op.alter_column("vehicle_number", existing_type=sa.String(length=50), nullable=False)
        batch_op.alter_column("consignee_phone", existing_type=sa.String(length=50), nullable=False)
        batch_op.alter_column("consignor_phone", existing_type=sa.String(length=50), nullable=False)
        batch_op.drop_column("gst_paid_by")
        batch_op.drop_column("declared_goods_value")
        batch_op.drop_column("eway_bill_number")
