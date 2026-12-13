import datetime as dt
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Request, Response, Query
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api import deps
from app import crud, models, trial
from app.core.periods import db_utc, resolve_period
from app.schemas import (
    LorryReceiptCreate,
    LorryReceiptUpdate,
    LorryReceiptOut,
    LorryReceiptListItem,
    PartyCreate,
    PartyOut,
    StatusUpdate,
    StatusHistoryOut,
)
from app.pdf_service import generate_lr_pdf
from app.core.config import settings

router = APIRouter(prefix="/lrs", tags=["lorry-receipts"])


def _whatsapp_number(phone: Optional[str]) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    return digits


@router.post("", response_model=LorryReceiptOut, status_code=status.HTTP_201_CREATED, include_in_schema=False)
@router.post("/", response_model=LorryReceiptOut, status_code=status.HTTP_201_CREATED)
def create_lr(
    lr_in: LorryReceiptCreate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    company = db.query(models.Company).filter(models.Company.id == current_user.company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company not configured")
    trial.require_lr_action_allowed(db, company)
    try:
        lr = crud.create_lr(db, lr_in, company, current_user, finalize=False)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    from app.crud import add_audit_log

    add_audit_log(
        db,
        "create_lr_draft",
        "lorry_receipt",
        str(lr.id),
        lr.lr_number,
        current_user,
        request.client.host if request.client else None,
        after_values=crud.audit_snapshot(lr, list(lr_in.model_dump().keys())),
    )
    db.commit()
    return lr


@router.get("", response_model=dict, include_in_schema=False)
@router.get("/", response_model=dict)
def list_lrs(
    search: Optional[str] = None,
    status: Optional[str] = None,
    period: Optional[str] = None,
    from_: Optional[dt.date] = Query(None, alias="from"),
    to_: Optional[dt.date] = Query(None, alias="to"),
    party_ids: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    created_from = created_to = None
    if period:
        try:
            period_range = resolve_period(period, from_, to_)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        created_from = db_utc(period_range.start_utc, db)
        created_to = db_utc(period_range.end_utc, db)

    ids: Optional[List[int]] = None
    if party_ids:
        ids = []
        for chunk in party_ids.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            try:
                ids.append(int(chunk))
            except ValueError:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid party id '{chunk}'")
        ids = ids or None

    items, total = crud.list_lrs(
        db,
        search=search,
        status=status,
        skip=skip,
        limit=limit,
        company_id=current_user.company_id,
        party_ids=ids,
        created_from=created_from,
        created_to=created_to,
    )
    return {
        "items": [LorryReceiptListItem.model_validate(i) for i in items],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/{lr_id}", response_model=LorryReceiptOut)
def get_lr(
    lr_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    return lr


@router.post("/{lr_id}/party", response_model=PartyOut)
def save_lr_party_as_master(
    lr_id: int,
    request: Request,
    role: str = Query(..., pattern="^(consignor|consignee)$"),
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    """Save an LR's consignor/consignee snapshot to the party master and link it."""
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    if getattr(lr, f"{role}_party_id") is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This LR already has a saved {role} party.",
        )

    try:
        party_in = PartyCreate(
            name=getattr(lr, f"{role}_name"),
            address_line_1=getattr(lr, f"{role}_address"),
            phone=getattr(lr, f"{role}_phone"),
            gstin=getattr(lr, f"{role}_gstin"),
            role_hint=role,
        )
    except ValidationError as exc:
        message = exc.errors()[0].get("msg", "Invalid party details") if exc.errors() else "Invalid party details"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

    existing = crud.get_party_by_gstin(db, current_user.company_id, party_in.gstin)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"GSTIN {party_in.gstin} already belongs to existing party "
                f"'{existing.name}' (id {existing.id})."
            ),
        )

    party = crud.create_party(db, party_in, current_user.company_id, current_user)
    setattr(lr, f"{role}_party_id", party.id)
    db.add(lr)
    db.commit()
    crud.add_audit_log(
        db,
        "save_lr_party",
        "party",
        str(party.id),
        f"{lr.lr_number} {role}: {party.name}",
        current_user,
        request.client.host if request.client and request.client else None,
    )
    db.commit()
    return party


@router.put("/{lr_id}", response_model=LorryReceiptOut)
def update_lr(
    lr_id: int,
    lr_in: LorryReceiptUpdate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    if not lr.is_draft:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot edit a finalized LR")
    changed_fields = list(lr_in.model_dump(exclude_unset=True).keys())
    before = crud.audit_snapshot(lr, changed_fields)
    lr = crud.update_lr(db, lr, lr_in)
    from app.crud import add_audit_log

    add_audit_log(
        db,
        "update_lr",
        "lorry_receipt",
        str(lr.id),
        lr.lr_number,
        current_user,
        request.client.host if request.client else None,
        before_values=before,
        after_values=crud.audit_snapshot(lr, changed_fields),
    )
    db.commit()
    return lr


@router.delete("/{lr_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lr(
    lr_id: int,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    if not lr.is_draft:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete a finalized LR")
    audit_fields = [
        column.name
        for column in models.LorryReceipt.__table__.columns
        if column.name != "tracking_token"
    ]
    before = crud.audit_snapshot(lr, audit_fields)
    crud.delete_lr(db, lr)
    from app.crud import add_audit_log

    add_audit_log(
        db,
        "delete_lr",
        "lorry_receipt",
        str(lr.id),
        lr.lr_number,
        current_user,
        request.client.host if request.client else None,
        before_values=before,
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{lr_id}/finalize", response_model=LorryReceiptOut)
def finalize_lr(
    lr_id: int,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    company = db.query(models.Company).filter(models.Company.id == current_user.company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company not configured")
    trial.require_lr_action_allowed(db, company)
    snap_fields = ["is_draft", "status", "finalized_at"]
    before = crud.audit_snapshot(lr, snap_fields)
    lr = crud.finalize_lr(db, lr, current_user)
    from app.crud import add_audit_log

    add_audit_log(
        db,
        "finalize_lr",
        "lorry_receipt",
        str(lr.id),
        lr.lr_number,
        current_user,
        request.client.host if request.client else None,
        before_values=before,
        after_values=crud.audit_snapshot(lr, snap_fields),
    )
    db.commit()
    return lr


@router.post("/{lr_id}/status", response_model=dict)
def update_lr_status(
    lr_id: int,
    status_in: StatusUpdate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    if lr.is_draft:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot update status of a draft LR")
    previous_status = lr.status
    try:
        lr, history = crud.update_status(db, lr, status_in, current_user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    from app.crud import add_audit_log

    add_audit_log(
        db,
        "update_status",
        "lorry_receipt",
        str(lr.id),
        f"{lr.lr_number}: {previous_status} -> {status_in.new_status}",
        current_user,
        request.client.host if request.client else None,
        before_values={"status": previous_status},
        after_values={"status": lr.status},
    )
    db.commit()
    return {"lr_id": lr.id, "lr_number": lr.lr_number, "status": lr.status, "history_id": history.id}


@router.get("/{lr_id}/history", response_model=list[StatusHistoryOut])
def get_lr_history(
    lr_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    history = crud.get_status_history(db, lr_id)
    return [
        StatusHistoryOut(
            id=h.id,
            previous_status=h.previous_status,
            new_status=h.new_status,
            location=h.location,
            remarks=h.remarks,
            updated_by=h.updated_by.full_name if h.updated_by else "",
            created_at=h.created_at,
        )
        for h in history
    ]


@router.get("/{lr_id}/pdf")
def download_lr_pdf(
    lr_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    company = lr.company or crud.get_company(db)
    if not company:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company not configured")
    pdf_bytes = generate_lr_pdf(lr, company)
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="LR-{lr.lr_number}.pdf"'},
    )


@router.get("/{lr_id}/whatsapp")
def get_lr_whatsapp(
    lr_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    lr = crud.get_lr(db, lr_id, company_id=current_user.company_id)
    if not lr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LR not found")
    tracking_url = f"{settings.FRONTEND_URL}/track/{lr.tracking_token}" if lr.tracking_token else ""
    message = (
        f"Your consignment has been booked. LR No: {lr.lr_number}. "
        f"Route: {lr.origin} to {lr.destination}. "
        f"Vehicle: {lr.vehicle_number or '—'}. "
        f"Track your shipment: {tracking_url}"
    )
    # WhatsApp click-to-chat: https://wa.me/<phone>?text=<urlencoded>
    import urllib.parse

    phone = _whatsapp_number(lr.consignee_phone)
    if not phone:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Consignee phone number is missing")
    wa_url = f"https://wa.me/{phone}?text={urllib.parse.quote(message)}"
    return {
        "phone": phone,
        "message": message,
        "whatsapp_url": wa_url,
        "note": "Manual send via WhatsApp click-to-chat. Not an automated notification.",
    }
