from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api import deps
from app import crud, models
from app.schemas import DashboardStats
from app.core.config import settings
import datetime as dt

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def get_stats(
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    total = db.query(models.LorryReceipt).filter(models.LorryReceipt.company_id == current_user.company_id).count()
    in_transit = (
        db.query(models.LorryReceipt)
        .filter(models.LorryReceipt.company_id == current_user.company_id)
        .filter(models.LorryReceipt.status.in_(["Dispatched", "In Transit", "Out for Delivery"]))
        .count()
    )
    delivered = (
        db.query(models.LorryReceipt)
        .filter(models.LorryReceipt.company_id == current_user.company_id)
        .filter(models.LorryReceipt.status == "Delivered")
        .count()
    )
    awaiting_dispatch = (
        db.query(models.LorryReceipt)
        .filter(models.LorryReceipt.company_id == current_user.company_id)
        .filter(models.LorryReceipt.status == "Booked")
        .count()
    )
    return DashboardStats(
        total_lrs=total,
        in_transit=in_transit,
        delivered=delivered,
        awaiting_dispatch=awaiting_dispatch,
    )


@router.get("/recent")
def get_recent(
    limit: int = 10,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    items = (
        db.query(models.LorryReceipt)
        .filter(models.LorryReceipt.company_id == current_user.company_id)
        .order_by(models.LorryReceipt.created_at.desc())
        .limit(limit)
        .all()
    )
    return items
