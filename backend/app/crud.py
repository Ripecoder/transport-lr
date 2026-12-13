import datetime as dt
import secrets
from decimal import Decimal
from typing import Optional, List, Tuple

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_, desc

from app import models
from app import schemas
from app.core.config import settings
from app.auth import get_password_hash


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def validate_status_change(current: str, new: str) -> None:
    """Allow forward progress (including fast-forward) but never silent regression.

    A delivery exception can be recorded from any in-flight status. Once an LR is
    delivered it is terminal, so moving it back into the pipeline is rejected.
    """
    if current == new:
        return
    order = ["Booked", "Dispatched", "In Transit", "Out for Delivery", "Delivered"]
    valid = set(order) | {"Delivery Exception"}
    if current not in valid or new not in valid:
        raise ValueError(f"Unknown status: {new}")
    if current == "Delivered":
        raise ValueError("Cannot change status of a delivered LR")
    if new == "Delivery Exception":
        return
    if current == "Delivery Exception":
        if new not in {"In Transit", "Out for Delivery", "Delivered"}:
            raise ValueError(f"Cannot change status from {current} to {new}")
        return
    if order.index(new) <= order.index(current):
        raise ValueError(f"Cannot change status from {current} to {new}")


def get_company(db: Session) -> Optional[models.Company]:
    return db.query(models.Company).first()


def create_company(db: Session, company_in: schemas.CompanyCreate) -> models.Company:
    company = models.Company(**company_in.model_dump())
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def update_company(db: Session, company_in: schemas.CompanyUpdate) -> models.Company:
    company = get_company(db)
    if not company:
        raise ValueError("No company configured")
    data = company_in.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(company, key, value)
    company.updated_at = _utcnow()
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.email == email).first()


def create_user(db: Session, user_in: schemas.UserCreate, company_id: int) -> models.User:
    user = models.User(
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        role=user_in.role,
        is_active=user_in.is_active,
        company_id=company_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> Optional[models.User]:
    user = get_user_by_email(db, email)
    if not user:
        return None
    from app.auth import verify_password

    if not verify_password(password, user.password_hash):
        return None
    return user


# --- LR number generation with concurrency safety ---
def generate_next_lr_number(db: Session, company: models.Company) -> str:
    """Atomically reserve the next LR number for a company using SELECT FOR UPDATE.

    The company row is locked for the duration of the transaction so concurrent
    LR creation cannot generate duplicate numbers. The database is the source of
    truth for numbering.
    """
    # Lock the company row
    locked = (
        db.query(models.Company)
        .filter(models.Company.id == company.id)
        .with_for_update()
        .first()
    )
    if locked is None:
        raise ValueError("Company not found")

    prefix = locked.lr_prefix or "LR"
    seq = locked.next_lr_sequence or 1
    lr_number = f"{prefix}-{dt.date.today().year}-{seq:05d}"

    # Ensure uniqueness defensively
    existing = db.query(models.LorryReceipt).filter(models.LorryReceipt.lr_number == lr_number).first()
    if existing:
        # Bump until free (should not happen with the lock, but be safe)
        while True:
            seq += 1
            lr_number = f"{prefix}-{dt.date.today().year}-{seq:05d}"
            existing = db.query(models.LorryReceipt).filter(models.LorryReceipt.lr_number == lr_number).first()
            if not existing:
                break

    locked.next_lr_sequence = seq + 1
    db.add(locked)
    db.flush()
    return lr_number


def create_lr(db: Session, lr_in: schemas.LorryReceiptCreate, company: models.Company, created_by: models.User, finalize: bool = False) -> models.LorryReceipt:
    lr_number = generate_next_lr_number(db, company)
    data = lr_in.model_dump()
    lr = models.LorryReceipt(
        lr_number=lr_number,
        company_id=company.id,
        created_by_id=created_by.id,
        is_draft=not finalize,
        status="Booked",
        finalized_at=_utcnow() if finalize else None,
        tracking_token=None if not finalize else secrets.token_urlsafe(settings.TRACKING_TOKEN_BYTES),
        **data,
    )
    db.add(lr)
    db.flush()

    if finalize:
        _add_status_history(db, lr, None, "Booked", created_by)

    db.commit()
    db.refresh(lr)
    return lr


def get_lr(db: Session, lr_id: int, company_id: Optional[int] = None) -> Optional[models.LorryReceipt]:
    query = (
        db.query(models.LorryReceipt)
        .options(joinedload(models.LorryReceipt.created_by), joinedload(models.LorryReceipt.status_histories).joinedload(models.ShipmentStatusHistory.updated_by))
        .filter(models.LorryReceipt.id == lr_id)
    )
    if company_id is not None:
        query = query.filter(models.LorryReceipt.company_id == company_id)
    return query.first()


def get_lr_by_number(db: Session, lr_number: str) -> Optional[models.LorryReceipt]:
    return db.query(models.LorryReceipt).filter(models.LorryReceipt.lr_number == lr_number).first()


def get_lr_by_token(db: Session, token: str) -> Optional[models.LorryReceipt]:
    return (
        db.query(models.LorryReceipt)
        .options(joinedload(models.LorryReceipt.company))
        .filter(models.LorryReceipt.tracking_token == token)
        .first()
    )


def list_lrs(
    db: Session,
    search: Optional[str] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    company_id: Optional[int] = None,
    party_ids: Optional[List[int]] = None,
    created_from: Optional[dt.datetime] = None,
    created_to: Optional[dt.datetime] = None,
) -> Tuple[List[models.LorryReceipt], int]:
    query = db.query(models.LorryReceipt).options(joinedload(models.LorryReceipt.created_by))
    if company_id is not None:
        query = query.filter(models.LorryReceipt.company_id == company_id)
    if created_from is not None:
        query = query.filter(models.LorryReceipt.created_at >= created_from)
    if created_to is not None:
        query = query.filter(models.LorryReceipt.created_at <= created_to)
    if party_ids:
        query = query.filter(
            or_(
                models.LorryReceipt.consignor_party_id.in_(party_ids),
                models.LorryReceipt.consignee_party_id.in_(party_ids),
            )
        )
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                models.LorryReceipt.lr_number.ilike(like),
                models.LorryReceipt.vehicle_number.ilike(like),
                models.LorryReceipt.consignor_name.ilike(like),
                models.LorryReceipt.consignee_name.ilike(like),
            )
        )
    if status:
        query = query.filter(models.LorryReceipt.status == status)
    total = query.count()
    items = query.order_by(desc(models.LorryReceipt.created_at)).offset(skip).limit(limit).all()
    return items, total


def update_lr(db: Session, lr: models.LorryReceipt, lr_in: schemas.LorryReceiptUpdate) -> models.LorryReceipt:
    data = lr_in.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(lr, key, value)
    lr.updated_at = _utcnow()
    db.add(lr)
    db.commit()
    db.refresh(lr)
    return lr


def finalize_lr(db: Session, lr: models.LorryReceipt, current_user: models.User) -> models.LorryReceipt:
    if not lr.is_draft:
        return lr
    if lr.tracking_token is None:
        lr.tracking_token = secrets.token_urlsafe(settings.TRACKING_TOKEN_BYTES)
    lr.is_draft = False
    lr.finalized_at = _utcnow()
    lr.status = "Booked"
    lr.updated_at = _utcnow()
    db.add(lr)
    _add_status_history(db, lr, None, "Booked", current_user)
    db.commit()
    db.refresh(lr)
    return lr


def delete_lr(db: Session, lr: models.LorryReceipt) -> None:
    db.delete(lr)
    db.commit()


# --- Status history ---
def _add_status_history(db: Session, lr: models.LorryReceipt, previous_status: Optional[str], new_status: str, updated_by: models.User, location: Optional[str] = None, remarks: Optional[str] = None) -> models.ShipmentStatusHistory:
    history = models.ShipmentStatusHistory(
        lorry_receipt_id=lr.id,
        previous_status=previous_status,
        new_status=new_status,
        location=location,
        remarks=remarks,
        updated_by_id=updated_by.id,
    )
    db.add(history)
    db.flush()
    return history


def update_status(db: Session, lr: models.LorryReceipt, status_in: schemas.StatusUpdate, current_user: models.User) -> Tuple[models.LorryReceipt, models.ShipmentStatusHistory]:
    previous_status = lr.status
    new_status = status_in.new_status
    validate_status_change(previous_status, new_status)

    lr.status = new_status
    lr.updated_at = _utcnow()
    if new_status == "Delivered" and lr.estimated_delivery_date is None:
        lr.estimated_delivery_date = dt.date.today()
    db.add(lr)
    history = _add_status_history(db, lr, previous_status, new_status, current_user, status_in.location, status_in.remarks)
    db.commit()
    db.refresh(lr)
    db.refresh(history)
    return lr, history


def get_status_history(db: Session, lr_id: int) -> List[models.ShipmentStatusHistory]:
    return (
        db.query(models.ShipmentStatusHistory)
        .options(joinedload(models.ShipmentStatusHistory.updated_by))
        .filter(models.ShipmentStatusHistory.lorry_receipt_id == lr_id)
        .order_by(models.ShipmentStatusHistory.created_at.asc())
        .all()
    )


# --- Parties ---
def get_party(db: Session, party_id: int, company_id: Optional[int] = None) -> Optional[models.Party]:
    query = db.query(models.Party).filter(models.Party.id == party_id)
    if company_id is not None:
        query = query.filter(models.Party.company_id == company_id)
    return query.first()


def get_party_by_gstin(db: Session, company_id: int, gstin: Optional[str]) -> Optional[models.Party]:
    if not gstin:
        return None
    return (
        db.query(models.Party)
        .filter(models.Party.company_id == company_id, models.Party.gstin == gstin)
        .first()
    )


def _party_role_filter(query, role: Optional[str]):
    if role in ("consignor", "consignee"):
        return query.filter(models.Party.role_hint.in_([role, "both"]))
    return query


def search_parties(
    db: Session,
    company_id: int,
    q: Optional[str] = None,
    role: Optional[str] = None,
    limit: int = 10,
    active_only: bool = True,
) -> List[models.Party]:
    query = db.query(models.Party).filter(models.Party.company_id == company_id)
    if active_only:
        query = query.filter(models.Party.is_active == True)  # noqa: E712
    query = _party_role_filter(query, role)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                models.Party.name.ilike(like),
                models.Party.gstin.ilike(like),
                models.Party.phone.ilike(like),
                models.Party.city.ilike(like),
            )
        )
    return query.order_by(models.Party.name.asc()).limit(max(1, min(limit, 50))).all()


def list_parties(
    db: Session,
    company_id: int,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    role: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> Tuple[List[models.Party], int]:
    query = db.query(models.Party).filter(models.Party.company_id == company_id)
    if is_active is not None:
        query = query.filter(models.Party.is_active == is_active)
    query = _party_role_filter(query, role)
    if search and search.strip():
        like = f"%{search.strip()}%"
        query = query.filter(
            or_(
                models.Party.name.ilike(like),
                models.Party.gstin.ilike(like),
                models.Party.phone.ilike(like),
                models.Party.city.ilike(like),
            )
        )
    total = query.count()
    items = query.order_by(models.Party.name.asc()).offset(skip).limit(limit).all()
    return items, total


def create_party(
    db: Session,
    party_in: schemas.PartyCreate,
    company_id: int,
    created_by: Optional[models.User] = None,
) -> models.Party:
    party = models.Party(
        **party_in.model_dump(),
        company_id=company_id,
        created_by_id=created_by.id if created_by else None,
    )
    db.add(party)
    db.commit()
    db.refresh(party)
    return party


def update_party(db: Session, party: models.Party, party_in: schemas.PartyUpdate) -> models.Party:
    data = party_in.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(party, key, value)
    party.updated_at = _utcnow()
    db.add(party)
    db.commit()
    db.refresh(party)
    return party


def delete_party(db: Session, party: models.Party) -> None:
    db.delete(party)
    db.commit()


def party_lr_count(db: Session, party_id: int) -> int:
    return (
        db.query(models.LorryReceipt)
        .filter(
            or_(
                models.LorryReceipt.consignor_party_id == party_id,
                models.LorryReceipt.consignee_party_id == party_id,
            )
        )
        .count()
    )


# --- Audit log ---
def audit_snapshot(obj, fields: List[str]) -> dict:
    values = {}
    for field in fields:
        value = getattr(obj, field, None)
        if isinstance(value, (dt.datetime, dt.date)):
            value = value.isoformat()
        elif isinstance(value, Decimal):
            value = float(value)
        values[field] = value
    return values


def add_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    details: Optional[str] = None,
    user: Optional[models.User] = None,
    ip_address: Optional[str] = None,
    before_values: Optional[dict] = None,
    after_values: Optional[dict] = None,
) -> models.AuditLog:
    log = models.AuditLog(
        user_id=user.id if user else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        before_values=before_values,
        after_values=after_values,
        ip_address=ip_address,
    )
    db.add(log)
    db.flush()
    return log


# --- Seed demo ---
def seed_demo_data(db: Session) -> None:
    if db.query(models.Company).first():
        return
    company = models.Company(
        name=settings.COMPANY_NAME_DEFAULT,
        address=settings.COMPANY_ADDRESS_DEFAULT,
        phone=settings.COMPANY_PHONE_DEFAULT,
        gstin=settings.COMPANY_GSTIN_DEFAULT,
        lr_prefix=settings.LR_PREFIX_DEFAULT,
        next_lr_sequence=settings.NEXT_LR_SEQUENCE_DEFAULT,
        terms_conditions=settings.DEFAULT_TERMS,
    )
    db.add(company)
    db.flush()

    admin = models.User(
        email="admin@transport.com",
        password_hash=get_password_hash("admin123"),
        full_name="Office Admin",
        role="admin",
        company_id=company.id,
    )
    employee = models.User(
        email="employee@transport.com",
        password_hash=get_password_hash("employee123"),
        full_name="Desk Employee",
        role="employee",
        company_id=company.id,
    )
    db.add_all([admin, employee])
    db.flush()

    sample_lrs = [
        {
            "lr_number": f"{company.lr_prefix}-{dt.date.today().year}-00001",
            "booking_date": dt.date.today(),
            "payment_type": "To Pay",
            "consignor_name": "Rajesh Traders",
            "consignor_address": "45 Market Road, Pune, Maharashtra",
            "consignor_phone": "+91-98765 00001",
            "consignee_name": "Shivam Enterprises",
            "consignee_address": "12 Station Plaza, Mumbai, Maharashtra",
            "consignee_phone": "+91-98765 00002",
            "origin": "Pune",
            "destination": "Mumbai",
            "vehicle_number": "MH12AB1234",
            "driver_name": "Suresh Rao",
            "driver_phone": "+91-98765 00010",
            "goods_description": "Textile garments",
            "packages_count": 12,
            "actual_weight": 450.00,
            "charged_weight": 450.00,
            "freight_amount": 4500.00,
            "additional_charges": 200.00,
            "remarks": "Handle with care",
            "is_draft": False,
            "status": "In Transit",
            "tracking_token": secrets.token_urlsafe(settings.TRACKING_TOKEN_BYTES),
            "finalized_at": _utcnow(),
            "company_id": company.id,
            "created_by_id": employee.id,
        },
        {
            "lr_number": f"{company.lr_prefix}-{dt.date.today().year}-00002",
            "booking_date": dt.date.today(),
            "payment_type": "Paid",
            "consignor_name": "Gupta Textiles",
            "consignor_address": "8 Industrial Area, Nashik, Maharashtra",
            "consignor_phone": "+91-98765 00003",
            "consignee_name": "Patel Traders",
            "consignee_address": "34 Linking Road, Mumbai, Maharashtra",
            "consignee_phone": "+91-98765 00004",
            "origin": "Nashik",
            "destination": "Mumbai",
            "vehicle_number": "MH04CD5678",
            "driver_name": "Vijay Singh",
            "driver_phone": "+91-98765 00011",
            "goods_description": "Electronics",
            "packages_count": 6,
            "actual_weight": 120.00,
            "charged_weight": 130.00,
            "freight_amount": 2600.00,
            "additional_charges": 0.00,
            "remarks": None,
            "is_draft": False,
            "status": "Delivered",
            "tracking_token": secrets.token_urlsafe(settings.TRACKING_TOKEN_BYTES),
            "finalized_at": _utcnow(),
            "company_id": company.id,
            "created_by_id": employee.id,
        },
        {
            "lr_number": f"{company.lr_prefix}-{dt.date.today().year}-00003",
            "booking_date": dt.date.today(),
            "payment_type": "To Be Billed",
            "consignor_name": "Kumar Agencies",
            "consignor_address": "101 MG Road, Pune, Maharashtra",
            "consignor_phone": "+91-98765 00005",
            "consignee_name": "Sharma Goods",
            "consignee_address": "78 Dadar East, Mumbai, Maharashtra",
            "consignee_phone": "+91-98765 00006",
            "origin": "Pune",
            "destination": "Mumbai",
            "vehicle_number": "MH14EF9012",
            "driver_name": None,
            "driver_phone": None,
            "goods_description": "Furniture",
            "packages_count": 4,
            "actual_weight": 300.00,
            "charged_weight": None,
            "freight_amount": 6000.00,
            "additional_charges": 500.00,
            "remarks": "Deliver to ground floor",
            "is_draft": False,
            "status": "Booked",
            "tracking_token": secrets.token_urlsafe(settings.TRACKING_TOKEN_BYTES),
            "finalized_at": _utcnow(),
            "company_id": company.id,
            "created_by_id": employee.id,
        },
    ]
    for s in sample_lrs:
        lr = models.LorryReceipt(**s)
        db.add(lr)
        db.flush()
        hist = models.ShipmentStatusHistory(
            lorry_receipt_id=lr.id,
            previous_status=None,
            new_status=lr.status,
            location=None,
            remarks="Initial booking",
            updated_by_id=employee.id,
        )
        db.add(hist)

    # Advance next_lr_sequence past samples
    company.next_lr_sequence = 4
    db.add(company)
    db.commit()
