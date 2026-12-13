import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app import crud, models, trial
from app.api import deps
from app.core.periods import IST
from app.schemas import TrialExtensionIn, TrialStatusOut

router = APIRouter(prefix="/subscription", tags=["subscription"])


def _company_for(db: Session, company_id: int) -> models.Company:
    company = db.query(models.Company).filter(models.Company.id == company_id).first()
    if not company:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Company not configured",
        )
    return company


def _status_response(state: trial.TrialState) -> TrialStatusOut:
    values = trial.trial_state_utc_values(state)
    return TrialStatusOut(
        subscription_status=state.subscription_status,
        trial_started_at=values["trial_started_at"],
        trial_ends_at=values["trial_ends_at"],
        trial_lr_limit=state.trial_lr_limit,
        finalized_lr_count=state.finalized_lr_count,
        remaining_lrs=state.remaining_lrs,
        days_left=state.days_left,
        is_blocked=state.is_blocked,
        blocked_code=state.blocked_code,
        blocked_message=state.blocked_message,
        whatsapp_url=state.whatsapp_url,
    )


@router.get("/status", response_model=TrialStatusOut)
def get_subscription_status(
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    company = _company_for(db, current_user.company_id)
    return _status_response(trial.get_trial_state(db, company))


@router.post("/trial/extend", response_model=TrialStatusOut)
def extend_trial(
    extension: TrialExtensionIn,
    request: Request,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.require_admin),
):
    company = _company_for(db, current_user.company_id)
    before_values = crud.audit_snapshot(
        company, ["trial_ends_at", "subscription_status"]
    )

    new_end = extension.trial_ends_at
    if new_end.tzinfo is None:
        new_end = new_end.replace(tzinfo=IST)
    company.trial_ends_at = new_end.astimezone(dt.timezone.utc).replace(tzinfo=None)
    db.add(company)
    db.flush()

    crud.add_audit_log(
        db,
        "extend_trial",
        "company",
        str(company.id),
        extension.reason,
        current_user,
        request.client.host if request.client else None,
        before_values=before_values,
        after_values=crud.audit_snapshot(
            company, ["trial_ends_at", "subscription_status"]
        ),
    )
    db.commit()
    db.refresh(company)

    return _status_response(trial.get_trial_state(db, company))
