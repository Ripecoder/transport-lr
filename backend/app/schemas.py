from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, EmailStr, field_validator
import datetime as dt

from app.gstin import validate_gstin
from app.models import VALID_STATUSES, VALID_PAYMENT_TYPES, VALID_GST_PAID_BY, VALID_PARTY_ROLES


def _blank_to_none(value):
    return None if isinstance(value, str) and not value.strip() else value


# --- Company ---
class CompanyBase(BaseModel):
    name: str
    logo_url: Optional[str] = None
    address: str
    phone: str
    gstin: Optional[str] = None
    lr_prefix: str = "LR"
    next_lr_sequence: int = 1
    terms_conditions: str = ""


class CompanyCreate(CompanyBase):
    pass


class CompanyUpdate(BaseModel):
    name: Optional[str] = None
    logo_url: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    gstin: Optional[str] = None
    lr_prefix: Optional[str] = None
    next_lr_sequence: Optional[int] = None
    terms_conditions: Optional[str] = None

    @field_validator("logo_url", "gstin", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return _blank_to_none(v)


class CompanyOut(CompanyBase):
    id: int
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = ConfigDict(from_attributes=True)


# --- Subscription / trial ---
class TrialStatusOut(BaseModel):
    subscription_status: str
    trial_started_at: Optional[dt.datetime]
    trial_ends_at: Optional[dt.datetime]
    trial_lr_limit: int
    finalized_lr_count: int
    remaining_lrs: int
    days_left: int
    is_blocked: bool
    blocked_code: Optional[str]
    blocked_message: Optional[str]
    whatsapp_url: str


class TrialExtensionIn(BaseModel):
    trial_ends_at: dt.datetime
    reason: str = Field(..., min_length=1)

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A reason is required to extend the trial")
        return value


# --- User ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: str = "employee"
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class UserOut(UserBase):
    id: int
    company_id: int
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


# --- Lorry Receipt ---
class LorryReceiptBase(BaseModel):
    booking_date: dt.date
    payment_type: str = "To Pay"
    gst_invoice_number: Optional[str] = None
    eway_bill_number: Optional[str] = None
    declared_goods_value: Optional[float] = Field(None, ge=0)
    gst_paid_by: str = "Consignee"
    consignor_name: str
    consignor_address: str
    consignor_phone: Optional[str] = None
    consignor_gstin: Optional[str] = None
    consignor_party_id: Optional[int] = None
    consignee_name: str
    consignee_address: str
    consignee_phone: Optional[str] = None
    consignee_gstin: Optional[str] = None
    consignee_party_id: Optional[int] = None
    origin: str
    destination: str
    vehicle_number: Optional[str] = None
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None
    goods_description: str
    packages_count: int = Field(..., ge=1)
    actual_weight: float = Field(..., ge=0)
    charged_weight: Optional[float] = Field(None, ge=0)
    freight_amount: float = Field(..., ge=0)
    additional_charges: Optional[float] = Field(None, ge=0)
    remarks: Optional[str] = None
    estimated_delivery_date: Optional[dt.date] = None

    @field_validator(
        "gst_invoice_number", "eway_bill_number", "declared_goods_value",
        "consignor_phone", "consignor_gstin", "consignee_phone", "consignee_gstin",
        "vehicle_number", "driver_name", "driver_phone", "charged_weight",
        "additional_charges", "remarks", "estimated_delivery_date", mode="before",
    )
    @classmethod
    def blank_to_none(cls, v):
        return _blank_to_none(v)

    @field_validator("payment_type")
    @classmethod
    def validate_payment_type(cls, v):
        if v not in VALID_PAYMENT_TYPES:
            raise ValueError(f"payment_type must be one of {VALID_PAYMENT_TYPES}")
        return v

    @field_validator("gst_paid_by")
    @classmethod
    def validate_gst_paid_by(cls, v):
        if v not in VALID_GST_PAID_BY:
            raise ValueError(f"gst_paid_by must be one of {VALID_GST_PAID_BY}")
        return v


class LorryReceiptCreate(LorryReceiptBase):
    pass


class LorryReceiptUpdate(BaseModel):
    booking_date: Optional[dt.date] = None
    payment_type: Optional[str] = None
    gst_invoice_number: Optional[str] = None
    eway_bill_number: Optional[str] = None
    declared_goods_value: Optional[float] = Field(None, ge=0)
    gst_paid_by: Optional[str] = None
    consignor_name: Optional[str] = None
    consignor_address: Optional[str] = None
    consignor_phone: Optional[str] = None
    consignor_gstin: Optional[str] = None
    consignor_party_id: Optional[int] = None
    consignee_name: Optional[str] = None
    consignee_address: Optional[str] = None
    consignee_phone: Optional[str] = None
    consignee_gstin: Optional[str] = None
    consignee_party_id: Optional[int] = None
    origin: Optional[str] = None
    destination: Optional[str] = None
    vehicle_number: Optional[str] = None
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None
    goods_description: Optional[str] = None
    packages_count: Optional[int] = Field(None, ge=1)
    actual_weight: Optional[float] = Field(None, ge=0)
    charged_weight: Optional[float] = Field(None, ge=0)
    freight_amount: Optional[float] = Field(None, ge=0)
    additional_charges: Optional[float] = Field(None, ge=0)
    remarks: Optional[str] = None
    estimated_delivery_date: Optional[dt.date] = None

    @field_validator(
        "gst_invoice_number", "eway_bill_number", "declared_goods_value",
        "consignor_phone", "consignor_gstin", "consignee_phone", "consignee_gstin",
        "vehicle_number", "driver_name", "driver_phone", "charged_weight",
        "additional_charges", "remarks", "estimated_delivery_date", mode="before",
    )
    @classmethod
    def blank_to_none(cls, v):
        return _blank_to_none(v)

    @field_validator("payment_type")
    @classmethod
    def validate_payment_type(cls, v):
        if v is not None and v not in VALID_PAYMENT_TYPES:
            raise ValueError(f"payment_type must be one of {VALID_PAYMENT_TYPES}")
        return v

    @field_validator("gst_paid_by")
    @classmethod
    def validate_gst_paid_by(cls, v):
        if v is not None and v not in VALID_GST_PAID_BY:
            raise ValueError(f"gst_paid_by must be one of {VALID_GST_PAID_BY}")
        return v


class LorryReceiptOut(LorryReceiptBase):
    id: int
    lr_number: str
    is_draft: bool
    status: str
    tracking_token: Optional[str] = None
    finalized_at: Optional[dt.datetime] = None
    company_id: int
    created_by_id: int
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = ConfigDict(from_attributes=True)


class LorryReceiptListItem(BaseModel):
    id: int
    lr_number: str
    booking_date: dt.date
    payment_type: str
    consignor_name: str
    consignee_name: str
    vehicle_number: Optional[str] = None
    origin: str
    destination: str
    status: str
    freight_amount: float
    created_at: dt.datetime

    model_config = ConfigDict(from_attributes=True)


# --- Status ---
class StatusUpdate(BaseModel):
    new_status: str
    location: Optional[str] = None
    remarks: Optional[str] = None

    @field_validator("new_status")
    @classmethod
    def validate_status(cls, v):
        if v not in VALID_STATUSES:
            raise ValueError(f"new_status must be one of {VALID_STATUSES}")
        return v


class StatusHistoryOut(BaseModel):
    id: int
    previous_status: Optional[str]
    new_status: str
    location: Optional[str]
    remarks: Optional[str]
    updated_by: str
    created_at: dt.datetime

    model_config = ConfigDict(from_attributes=True)


# --- Tracking (public) ---
class TrackingOut(BaseModel):
    lr_number: str
    booking_date: dt.date
    origin: str
    destination: str
    vehicle_number: Optional[str] = None
    status: str
    last_update_time: Optional[dt.datetime]
    estimated_delivery_date: Optional[dt.date]
    company_name: str = ""
    company_phone: str = ""
    status_history: List[StatusHistoryOut]

    model_config = ConfigDict(from_attributes=True)


# --- WhatsApp ---
class WhatsAppMessage(BaseModel):
    phone: str
    lr_number: str
    origin: str
    destination: str
    vehicle_number: Optional[str] = None
    tracking_url: str


# --- Dashboard stats ---
class DashboardStats(BaseModel):
    total_lrs: int
    in_transit: int
    delivered: int
    awaiting_dispatch: int


# --- Parties ---
class PartyBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    address_line_1: str = Field(..., min_length=1)
    address_line_2: Optional[str] = None
    address_line_3: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    phone: Optional[str] = None
    gstin: Optional[str] = None
    email: Optional[EmailStr] = None
    notes: Optional[str] = None
    role_hint: str = "both"
    is_active: bool = True

    @field_validator(
        "address_line_2", "address_line_3", "city", "state", "pincode",
        "phone", "gstin", "email", "notes", mode="before",
    )
    @classmethod
    def blank_to_none(cls, v):
        return _blank_to_none(v)

    @field_validator("gstin", mode="before")
    @classmethod
    def normalize_and_validate_gstin(cls, v):
        return validate_gstin(v)

    @field_validator("role_hint")
    @classmethod
    def validate_role_hint(cls, v):
        if v not in VALID_PARTY_ROLES:
            raise ValueError(f"role_hint must be one of {VALID_PARTY_ROLES}")
        return v


class PartyCreate(PartyBase):
    pass


class PartyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    address_line_1: Optional[str] = Field(None, min_length=1)
    address_line_2: Optional[str] = None
    address_line_3: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    phone: Optional[str] = None
    gstin: Optional[str] = None
    email: Optional[EmailStr] = None
    notes: Optional[str] = None
    role_hint: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator(
        "address_line_2", "address_line_3", "city", "state", "pincode",
        "phone", "gstin", "email", "notes", mode="before",
    )
    @classmethod
    def blank_to_none(cls, v):
        return _blank_to_none(v)

    @field_validator("gstin", mode="before")
    @classmethod
    def normalize_and_validate_gstin(cls, v):
        return validate_gstin(v)

    @field_validator("role_hint")
    @classmethod
    def validate_role_hint(cls, v):
        if v is not None and v not in VALID_PARTY_ROLES:
            raise ValueError(f"role_hint must be one of {VALID_PARTY_ROLES}")
        return v


class PartyOut(PartyBase):
    id: int
    company_id: int
    created_by_id: Optional[int] = None
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = ConfigDict(from_attributes=True)


class PartySearchItem(BaseModel):
    id: int
    name: str
    gstin: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    role_hint: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


# --- Summary / party numbers ---
class SummaryOut(BaseModel):
    period: str
    from_date: Optional[dt.date] = None
    to_date: Optional[dt.date] = None
    start_iso: str
    end_iso: str
    date_range_label: str
    lr_count: int
    total_freight: float
    total_packages: int
    total_weight: float
    delivered_count: int
    in_transit_count: int
    exceptions_count: int
    status_counts: dict[str, int]
    payment_mode_counts: dict[str, int]
    payment_mode_freight: dict[str, float]
    party_ids: List[int] = []


class PartyNumbersOut(BaseModel):
    party_id: int
    period: str
    from_date: Optional[dt.date] = None
    to_date: Optional[dt.date] = None
    date_range_label: str
    as_consignor: int
    as_consignee: int
    total: int
    total_freight: float
    total_packages: int
    total_weight: float
    status_counts: dict[str, int]
