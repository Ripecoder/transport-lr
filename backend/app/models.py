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
    JSON,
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
    subscription_status: Mapped[str] = mapped_column(String(20), nullable=False, default="TRIAL")
    trial_started_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    trial_ends_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    trial_lr_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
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
    parties: Mapped[List["Party"]] = relationship(back_populates="company", cascade="all, delete-orphan")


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


class Party(Base):
    """Saved consignor/consignee profile.

    LRs keep their own copy of the party details, so editing a party never
    changes a printed or historical LR. The LR only references the party for
    grouping and reporting.
    """

    __tablename__ = "parties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line_1: Mapped[str] = mapped_column(Text, nullable=False)
    address_line_2: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    address_line_3: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    pincode: Mapped[Optional[str]] = mapped_column(String(12), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    gstin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    role_hint: Mapped[str] = mapped_column(String(20), nullable=False, default="both")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    company: Mapped["Company"] = relationship(back_populates="parties")
    created_by: Mapped[Optional["User"]] = relationship()

    __table_args__ = (
        Index(
            "ix_parties_company_gstin",
            "company_id",
            "gstin",
            unique=True,
            sqlite_where=text("gstin IS NOT NULL"),
            postgresql_where=text("gstin IS NOT NULL"),
        ),
        Index("ix_parties_company_name", "company_id", "name"),
    )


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
    consignor_party_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parties.id", ondelete="SET NULL"), nullable=True, index=True
    )

    consignee_name: Mapped[str] = mapped_column(String(255), nullable=False)
    consignee_address: Mapped[str] = mapped_column(Text, nullable=False)
    consignee_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    consignee_gstin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    consignee_party_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parties.id", ondelete="SET NULL"), nullable=True, index=True
    )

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
    consignor_party: Mapped[Optional["Party"]] = relationship(foreign_keys=[consignor_party_id])
    consignee_party: Mapped[Optional["Party"]] = relationship(foreign_keys=[consignee_party_id])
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
    """Append-only audit trail.

    The API exposes no routes that update or delete audit rows. Direct database
    access is outside the application's immutability guarantee.
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    before_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    after_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")


VALID_SUBSCRIPTION_STATUSES = ["TRIAL", "ACTIVE", "SUSPENDED"]
TRIAL_DAYS = 7
TRIAL_LR_LIMIT = 15

VALID_STATUSES = ["Booked", "Dispatched", "In Transit", "Out for Delivery", "Delivered", "Delivery Exception"]
VALID_PAYMENT_TYPES = ["To Pay", "Paid", "To Be Billed"]
PAYMENT_MODE_CODES = {"Paid": "PAID", "To Pay": "TO_PAY", "To Be Billed": "TBB"}
VALID_GST_PAID_BY = ["Consignor", "Consignee", "GTA RCM"]
VALID_PARTY_ROLES = ["consignor", "consignee", "both"]
IN_FLIGHT_STATUSES = ["Dispatched", "In Transit", "Out for Delivery"]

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
