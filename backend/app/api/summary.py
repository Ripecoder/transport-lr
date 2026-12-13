import datetime as dt
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import crud, models, schemas, summary
from app.api import deps
from app.core.periods import resolve_period

router = APIRouter(prefix="/summary", tags=["summary"])


def _parse_party_ids(raw: Optional[str]) -> Optional[List[int]]:
    if not raw:
        return None
    values: List[int] = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            values.append(int(chunk))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid party id '{chunk}'",
            )
    return values or None


def _resolve(period: str, from_: Optional[dt.date], to_: Optional[dt.date]):
    try:
        return resolve_period(period, from_, to_)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("", response_model=schemas.SummaryOut, include_in_schema=False)
@router.get("/", response_model=schemas.SummaryOut)
def get_summary(
    period: str = "month",
    from_: Optional[dt.date] = Query(None, alias="from"),
    to_: Optional[dt.date] = Query(None, alias="to"),
    party_ids: Optional[str] = None,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    period_range = _resolve(period, from_, to_)
    ids = _parse_party_ids(party_ids)
    return summary.compute_summary(db, current_user.company_id, period_range, ids)


@router.get("/export.csv")
def export_summary_csv(
    request: Request,
    period: str = "month",
    from_: Optional[dt.date] = Query(None, alias="from"),
    to_: Optional[dt.date] = Query(None, alias="to"),
    party_ids: Optional[str] = None,
    include_totals: bool = False,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_user),
):
    period_range = _resolve(period, from_, to_)
    ids = _parse_party_ids(party_ids)
    totals = summary.compute_summary(db, current_user.company_id, period_range, ids)

    crud.add_audit_log(
        db,
        "export_csv",
        "lorry_receipt",
        None,
        json.dumps(
            {
                "filters": {
                    "period": period_range.period,
                    "from": period_range.from_date.isoformat(),
                    "to": period_range.to_date.isoformat(),
                    "party_ids": ids or [],
                    "include_totals": include_totals,
                },
                "row_count": totals["lr_count"],
                "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
        ),
        current_user,
        request.client.host if request.client else None,
    )
    db.commit()

    filename = (
        f"transport-lr_{period_range.period}_{period_range.from_date.isoformat()}"
        f"_to_{period_range.to_date.isoformat()}.csv"
    )
    chunks = summary.iter_csv(
        db,
        current_user.company_id,
        period_range,
        ids,
        include_totals=include_totals,
        totals=totals,
    )
    return StreamingResponse(
        chunks,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Row-Count": str(totals["lr_count"]),
        },
    )
