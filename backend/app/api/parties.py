import datetime as dt
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import crud, models, schemas, summary
from app.api import deps
from app.core.periods import resolve_period

router = APIRouter(prefix="/parties", tags=["parties"])


def _conflict(existing: models.Party, gstin: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
            f"GSTIN {gstin} already belongs to existing party "
            f"'{existing.name}' (id {existing.id}). Use that party instead of creating a duplicate."
        ),
    )


@router.get("", response_model=dict, include_in_schema=False)
@router.get("/", response_model=dict)
def list_parties(
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    role: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    items, total = crud.list_parties(
        db,
        current_user.company_id,
        search=search,
        is_active=is_active,
        role=role,
        skip=skip,
        limit=limit,
    )
    return {
        "items": [schemas.PartyOut.model_validate(p) for p in items],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/search", response_model=List[schemas.PartySearchItem])
def search_parties(
    q: Optional[str] = None,
    role: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    return crud.search_parties(
        db, current_user.company_id, q=q, role=role, limit=limit, active_only=True
    )


@router.post("", response_model=schemas.PartyOut, status_code=status.HTTP_201_CREATED, include_in_schema=False)
@router.post("/", response_model=schemas.PartyOut, status_code=status.HTTP_201_CREATED)
def create_party(
    party_in: schemas.PartyCreate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    existing = crud.get_party_by_gstin(db, current_user.company_id, party_in.gstin)
    if existing:
        raise _conflict(existing, party_in.gstin or "")
    try:
        party = crud.create_party(db, party_in, current_user.company_id, current_user)
    except IntegrityError:
        db.rollback()
        existing = crud.get_party_by_gstin(db, current_user.company_id, party_in.gstin)
        if existing:
            raise _conflict(existing, party_in.gstin or "")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not save party")
    crud.add_audit_log(
        db, "create_party", "party", str(party.id), party.name, current_user,
        request.client.host if request.client else None,
        after_values=crud.audit_snapshot(party, list(party_in.model_dump().keys())),
    )
    db.commit()
    return party


@router.get("/{party_id}", response_model=schemas.PartyOut)
def get_party(
    party_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    party = crud.get_party(db, party_id, current_user.company_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    return party


@router.put("/{party_id}", response_model=schemas.PartyOut)
def update_party(
    party_id: int,
    party_in: schemas.PartyUpdate,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    party = crud.get_party(db, party_id, current_user.company_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    if party_in.gstin:
        existing = crud.get_party_by_gstin(db, current_user.company_id, party_in.gstin)
        if existing and existing.id != party.id:
            raise _conflict(existing, party_in.gstin)
    changed_fields = list(party_in.model_dump(exclude_unset=True).keys())
    before = crud.audit_snapshot(party, changed_fields)
    try:
        party = crud.update_party(db, party, party_in)
    except IntegrityError:
        db.rollback()
        existing = crud.get_party_by_gstin(db, current_user.company_id, party_in.gstin)
        if existing and existing.id != party.id:
            raise _conflict(existing, party_in.gstin or "")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not save party")
    crud.add_audit_log(
        db, "update_party", "party", str(party.id), party.name, current_user,
        request.client.host if request.client else None,
        before_values=before,
        after_values=crud.audit_snapshot(party, changed_fields),
    )
    db.commit()
    return party


@router.post("/{party_id}/deactivate", response_model=schemas.PartyOut)
def deactivate_party(
    party_id: int,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    party = crud.get_party(db, party_id, current_user.company_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    before = crud.audit_snapshot(party, ["is_active"])
    party = crud.update_party(db, party, schemas.PartyUpdate(is_active=False))
    crud.add_audit_log(
        db, "deactivate_party", "party", str(party.id), party.name, current_user,
        request.client.host if request.client else None,
        before_values=before,
        after_values=crud.audit_snapshot(party, ["is_active"]),
    )
    db.commit()
    return party


@router.post("/{party_id}/activate", response_model=schemas.PartyOut)
def activate_party(
    party_id: int,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    party = crud.get_party(db, party_id, current_user.company_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    before = crud.audit_snapshot(party, ["is_active"])
    party = crud.update_party(db, party, schemas.PartyUpdate(is_active=True))
    crud.add_audit_log(
        db, "activate_party", "party", str(party.id), party.name, current_user,
        request.client.host if request.client else None,
        before_values=before,
        after_values=crud.audit_snapshot(party, ["is_active"]),
    )
    db.commit()
    return party


@router.delete("/{party_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_party(
    party_id: int,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    party = crud.get_party(db, party_id, current_user.company_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    count = crud.party_lr_count(db, party.id)
    if count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete party '{party.name}' because it is linked to {count} LR(s). "
                "Deactivate it instead."
            ),
        )
    before = crud.audit_snapshot(party, list(models.Party.__table__.columns.keys()))
    crud.add_audit_log(
        db, "delete_party", "party", str(party.id), party.name, current_user,
        request.client.host if request.client else None,
        before_values=before,
    )
    crud.delete_party(db, party)
    db.commit()
    return None


@router.get("/{party_id}/numbers", response_model=schemas.PartyNumbersOut)
def party_numbers(
    party_id: int,
    period: str = "month",
    from_: Optional[dt.date] = Query(None, alias="from"),
    to_: Optional[dt.date] = Query(None, alias="to"),
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    party = crud.get_party(db, party_id, current_user.company_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    try:
        period_range = resolve_period(period, from_, to_)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return summary.compute_party_numbers(db, current_user.company_id, party.id, period_range)
