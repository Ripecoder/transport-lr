"""Single source of truth for trial and subscription access rules.

Trial dates are stored as naive UTC, like the rest of the project. Boundaries
are calculated in IST because the product promise is "23:59:59 IST on day 7".
"""

import datetime as dt
from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app import models
from app.core.config import settings
from app.core.periods import IST

UTC = dt.timezone.utc

TRIAL_BLOCKED_MESSAGE = (
    "You've completed your free trial. All your existing LRs, PDFs and CSV "
    "exports remain open anytime. To continue with unlimited LRs, contact us "
    "on WhatsApp and we'll activate your account."
)

TRIAL_EXPIRED = "TRIAL_EXPIRED"
LR_LIMIT_REACHED = "LR_LIMIT_REACHED"
SUBSCRIPTION_SUSPENDED = "SUBSCRIPTION_SUSPENDED"


@dataclass(frozen=True)
class TrialState:
    company_id: int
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


def _as_utc_naive(value: Optional[dt.datetime]) -> Optional[dt.datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _as_utc_aware(value: dt.datetime) -> dt.datetime:
    return _as_utc_naive(value).replace(tzinfo=UTC)


def compute_trial_ends_at(trial_started_at: dt.datetime) -> dt.datetime:
    """End of the 7th IST calendar day, including the first-login day."""
    started = _as_utc_naive(trial_started_at)
    if started is None:
        raise ValueError("trial_started_at is required")
    started_ist = started.replace(tzinfo=UTC).astimezone(IST)
    end_date = started_ist.date() + dt.timedelta(days=models.TRIAL_DAYS - 1)
    end_ist = dt.datetime.combine(end_date, dt.time(23, 59, 59), tzinfo=IST)
    return _as_utc_naive(end_ist)


def _effective_trial_end(company: models.Company) -> Optional[dt.datetime]:
    if company.trial_ends_at is not None:
        return _as_utc_naive(company.trial_ends_at)
    if company.trial_started_at is not None:
        return compute_trial_ends_at(company.trial_started_at)
    return None


def _is_expired(trial_ends_at: Optional[dt.datetime], now_utc: dt.datetime) -> bool:
    if trial_ends_at is None:
        return False
    return now_utc >= trial_ends_at + dt.timedelta(seconds=1)


def _days_left(trial_ends_at: Optional[dt.datetime], now_utc: dt.datetime) -> int:
    if trial_ends_at is None:
        return models.TRIAL_DAYS
    if _is_expired(trial_ends_at, now_utc):
        return 0
    end_ist = trial_ends_at.replace(tzinfo=UTC).astimezone(IST)
    now_ist = now_utc.replace(tzinfo=UTC).astimezone(IST)
    return max(0, (end_ist.date() - now_ist.date()).days + 1)


def finalized_lr_count(db: Session, company_id: int) -> int:
    return (
        db.query(func.count(models.LorryReceipt.id))
        .filter(
            models.LorryReceipt.company_id == company_id,
            models.LorryReceipt.is_draft == False,  # noqa: E712
        )
        .scalar()
        or 0
    )


def get_trial_state(
    db: Session,
    company: models.Company,
    now: Optional[dt.datetime] = None,
) -> TrialState:
    now_utc = _as_utc_naive(now or dt.datetime.now(UTC))
    status_value = company.subscription_status or "TRIAL"
    trial_ends_at = _effective_trial_end(company)
    count = finalized_lr_count(db, company.id)
    limit = company.trial_lr_limit or models.TRIAL_LR_LIMIT
    remaining = max(0, limit - count)

    expired = status_value == "TRIAL" and _is_expired(trial_ends_at, now_utc)
    limit_reached = status_value == "TRIAL" and count >= limit
    suspended = status_value == "SUSPENDED"

    blocked_code: Optional[str] = None
    if suspended:
        blocked_code = SUBSCRIPTION_SUSPENDED
    elif expired:
        blocked_code = TRIAL_EXPIRED
    elif limit_reached:
        blocked_code = LR_LIMIT_REACHED

    is_blocked = blocked_code is not None
    return TrialState(
        company_id=company.id,
        subscription_status=status_value,
        trial_started_at=_as_utc_naive(company.trial_started_at),
        trial_ends_at=trial_ends_at,
        trial_lr_limit=limit,
        finalized_lr_count=count,
        remaining_lrs=remaining,
        days_left=_days_left(trial_ends_at, now_utc),
        is_blocked=is_blocked,
        blocked_code=blocked_code,
        blocked_message=TRIAL_BLOCKED_MESSAGE if is_blocked else None,
        whatsapp_url=settings.TRIAL_WHATSAPP_URL,
    )


def require_lr_action_allowed(
    db: Session,
    company: models.Company,
    now: Optional[dt.datetime] = None,
) -> TrialState:
    state = get_trial_state(db, company, now=now)
    if state.is_blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": state.blocked_code, "message": TRIAL_BLOCKED_MESSAGE},
        )
    return state


def start_trial_on_login(
    db: Session,
    company_id: int,
    now: Optional[dt.datetime] = None,
) -> bool:
    """Start the trial exactly once, atomically, on a successful login."""
    now_utc = _as_utc_naive(now or dt.datetime.now(UTC))
    trial_ends_at = compute_trial_ends_at(now_utc)
    result = db.execute(
        update(models.Company)
        .where(
            models.Company.id == company_id,
            models.Company.subscription_status == "TRIAL",
            models.Company.trial_started_at.is_(None),
        )
        .values(
            trial_started_at=now_utc,
            trial_ends_at=func.coalesce(models.Company.trial_ends_at, trial_ends_at),
        )
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def trial_state_utc_values(state: TrialState) -> dict:
    """Values safe for JSON output; UTC datetimes are explicitly marked."""
    return {
        "trial_started_at": _as_utc_aware(state.trial_started_at) if state.trial_started_at else None,
        "trial_ends_at": _as_utc_aware(state.trial_ends_at) if state.trial_ends_at else None,
    }
