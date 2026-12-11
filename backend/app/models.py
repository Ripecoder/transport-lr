import datetime as dt
import secrets
from typing import Optional, List

from sqlalchemy import (
    String,
    Text,
    Integer,
    Numeric,
    Date,
    DateTime,
    ForeignKey,
    Boolean,
    Index,
    func,
    text,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.database import Base


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    gstin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    lr_prefix: Mapped[str] = mapped_column(String(20), nullable=False, default="LR")
    next_lr_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    terms_conditions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    users: Mapped[List["User"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    lorry_receipts: Mapped[List["LorryReceipt"]] = relationship(back_populates="company", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="employee")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    company: Mapped["Company"] = relationship(back_populates="users")
    lorry_receipts: Mapped[List["LorryReceipt"]] = relationship(back_populates="created_by")
    status_histories: Mapped[List["ShipmentStatusHistory"]] = relationship(back_populates="updated_by")
    audit_logs: Mapped[List["AuditLog"]] = relationship(back_populates="user")

    __table_args__ = (Index("ix_users_company_email", "company_id", "email", unique=True),)


class LorryReceipt(Base):
    __tablename__ = "lorry_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lr_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    booking_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    payment_type: Mapped[str] = mapped_column(String(20), nullable=False)
    gst_invoice_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    eway_bill_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    declared_goods_value: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    gst_paid_by: Mapped[str] = mapped_column(String(20), nullable=False, default="Consignee")

    consignor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    consignor_address: Mapped[str] = mapped_column(Text, nullable=False)
    consignor_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    consignor_gstin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    consignee_name: Mapped[str] = mapped_column(String(255), nullable=False)
    consignee_address: Mapped[str] = mapped_column(Text, nullable=False)
    consignee_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    consignee_gstin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    origin: Mapped[str] = mapped_column(String(255), nullable=False)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    vehicle_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    driver_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    driver_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    goods_description: Mapped[str] = mapped_column(Text, nullable=False)
    packages_count: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_weight: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    charged_weight: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    freight_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    additional_charges: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_draft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Booked")
    tracking_token: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True, index=True)
    estimated_delivery_date: Mapped[Optional[dt.date]] = mapped_column(Date, nullable=True)
    finalized_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    company: Mapped["Company"] = relationship(back_populates="lorry_receipts")
    created_by: Mapped["User"] = relationship(back_populates="lorry_receipts")
    status_histories: Mapped[List["ShipmentStatusHistory"]] = relationship(
        back_populates="lorry_receipt", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_lorry_receipts_company_lr_number", "company_id", "lr_number", unique=True),
        Index("ix_lorry_receipts_status", "status"),
        Index("ix_lorry_receipts_created_at", "created_at"),
    )


class ShipmentStatusHistory(Base):
    __tablename__ = "shipment_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lorry_receipt_id: Mapped[int] = mapped_column(
        ForeignKey("lorry_receipts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    new_status: Mapped[str] = mapped_column(String(30), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    lorry_receipt: Mapped["LorryReceipt"] = relationship(back_populates="status_histories")
    updated_by: Mapped["User"] = relationship(back_populates="status_histories")

    __table_args__ = (
        Index("ix_shipment_status_history_lr_created", "lorry_receipt_id", "created_at"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")


VALID_STATUSES = ["Booked", "Dispatched", "In Transit", "Out for Delivery", "Delivered", "Delivery Exception"]
VALID_PAYMENT_TYPES = ["To Pay", "Paid", "To Be Billed"]
VALID_GST_PAID_BY = ["Consignor", "Consignee", "GTA RCM"]

# Status transition rules: new_status -> allowed previous statuses (None = any)
STATUS_TRANSITIONS = {
    "Booked": None,
    "Dispatched": {"Booked"},
    "In Transit": {"Dispatched", "Booked"},
    "Out for Delivery": {"In Transit"},
    "Delivered": {"Out for Delivery", "In Transit"},
    "Delivery Exception": {"In Transit", "Out for Delivery"},
}

# Terminal statuses that should not regress forward without explicit correction allowed
TERMINAL_STATUSES = {"Delivered"}


def generate_tracking_token() -> str:
    return secrets.token_urlsafe(32)
