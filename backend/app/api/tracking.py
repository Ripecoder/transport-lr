from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db
from app import crud, models
from app.schemas import TrackingOut, StatusHistoryOut
from app.core.config import settings
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/track", tags=["tracking"])


@router.get("/{token}", response_model=TrackingOut)
@limiter.limit("30/minute")
def track_shipment(
    request: Request,
    response: Response,
    token: str,
    db: Session = Depends(get_db),
):
    lr = crud.get_lr_by_token(db, token)
    if not lr or lr.is_draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracking link not found")

    # Attach history
    history = crud.get_status_history(db, lr.id)

    # Last update time
    last_update = history[-1].created_at if history else None

    return TrackingOut(
        lr_number=lr.lr_number,
        booking_date=lr.booking_date,
        origin=lr.origin,
        destination=lr.destination,
        vehicle_number=lr.vehicle_number,
        status=lr.status,
        last_update_time=last_update,
        estimated_delivery_date=lr.estimated_delivery_date,
        status_history=[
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
        ],
    )
