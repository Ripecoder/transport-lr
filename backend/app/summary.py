"""Server-side aggregates and CSV export for the CA summary strip."""

import csv
import datetime as dt
import io
from typing import Iterable, List, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app import models
from app.core.periods import IST, PeriodRange, db_utc

CSV_HEADERS = [
    "LR Number",
    "LR Date",
    "Status",
    "Payment Mode",
    "Consignor Name",
    "Consignor GSTIN",
    "Consignee Name",
    "Consignee GSTIN",
    "Origin City",
    "Destination City",
    "Packages",
    "Weight (kg)",
    "Freight Amount (₹)",
    "Vehicle Number",
    "Driver Name",
    "Invoice Number",
    "Created By",
    "Created At (IST)",
]


def _apply_filters(
    query,
    db: Session,
    company_id: int,
    period: PeriodRange,
    party_ids: Optional[List[int]] = None,
    role: Optional[str] = None,
):
    query = query.filter(
        models.LorryReceipt.company_id == company_id,
        models.LorryReceipt.is_draft == False,  # noqa: E712
        models.LorryReceipt.created_at >= db_utc(period.start_utc, db),
        models.LorryReceipt.created_at <= db_utc(period.end_utc, db),
    )
    if party_ids:
        conditions = []
        if role in (None, "consignor"):
            conditions.append(models.LorryReceipt.consignor_party_id.in_(party_ids))
        if role in (None, "consignee"):
            conditions.append(models.LorryReceipt.consignee_party_id.in_(party_ids))
        if conditions:
            query = query.filter(or_(*conditions))
    return query


def _aggregate(db: Session, company_id: int, period: PeriodRange, party_ids=None, role=None) -> dict:
    query = _apply_filters(db.query(models.LorryReceipt), db, company_id, period, party_ids, role)
    total_lrs, freight, packages, weight = query.with_entities(
        func.count(models.LorryReceipt.id),
        func.coalesce(func.sum(models.LorryReceipt.freight_amount), 0),
        func.coalesce(func.sum(models.LorryReceipt.packages_count), 0),
        func.coalesce(func.sum(models.LorryReceipt.actual_weight), 0),
    ).one()

    status_rows = query.with_entities(
        models.LorryReceipt.status, func.count(models.LorryReceipt.id)
    ).group_by(models.LorryReceipt.status).all()
    status_counts = {status: 0 for status in models.VALID_STATUSES}
    for status, count in status_rows:
        status_counts[status] = int(count)

    payment_rows = query.with_entities(
        models.LorryReceipt.payment_type,
        func.count(models.LorryReceipt.id),
        func.coalesce(func.sum(models.LorryReceipt.freight_amount), 0),
    ).group_by(models.LorryReceipt.payment_type).all()
    payment_mode_counts = {code: 0 for code in models.PAYMENT_MODE_CODES.values()}
    payment_mode_freight = {code: 0.0 for code in models.PAYMENT_MODE_CODES.values()}
    for payment_type, count, mode_freight in payment_rows:
        code = models.PAYMENT_MODE_CODES.get(payment_type)
        if code is not None:
            payment_mode_counts[code] = int(count)
            payment_mode_freight[code] = float(mode_freight or 0)

    return {
        "lr_count": int(total_lrs or 0),
        "total_freight": float(freight or 0),
        "total_packages": int(packages or 0),
        "total_weight": float(weight or 0),
        "status_counts": status_counts,
        "payment_mode_counts": payment_mode_counts,
        "payment_mode_freight": payment_mode_freight,
    }


def compute_summary(
    db: Session,
    company_id: int,
    period: PeriodRange,
    party_ids: Optional[List[int]] = None,
) -> dict:
    data = _aggregate(db, company_id, period, party_ids)
    counts = data["status_counts"]
    return {
        "period": period.period,
        "from_date": period.from_date,
        "to_date": period.to_date,
        "start_iso": period.start_ist.isoformat(),
        "end_iso": period.end_ist.isoformat(),
        "date_range_label": period.label,
        **data,
        "delivered_count": counts.get("Delivered", 0),
        "in_transit_count": sum(counts.get(status, 0) for status in models.IN_FLIGHT_STATUSES),
        "exceptions_count": counts.get("Delivery Exception", 0),
        "party_ids": party_ids or [],
    }


def compute_party_numbers(
    db: Session,
    company_id: int,
    party_id: int,
    period: PeriodRange,
) -> dict:
    total = _aggregate(db, company_id, period, [party_id])
    as_consignor = _aggregate(db, company_id, period, [party_id], role="consignor")
    as_consignee = _aggregate(db, company_id, period, [party_id], role="consignee")
    return {
        "party_id": party_id,
        "period": period.period,
        "from_date": period.from_date,
        "to_date": period.to_date,
        "date_range_label": period.label,
        "as_consignor": as_consignor["lr_count"],
        "as_consignee": as_consignee["lr_count"],
        "total": total["lr_count"],
        "total_freight": total["total_freight"],
        "total_packages": total["total_packages"],
        "total_weight": total["total_weight"],
        "status_counts": total["status_counts"],
    }


def _ist_value(value: Optional[dt.datetime]) -> str:
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.timezone.utc)
    return value.astimezone(IST).strftime("%d-%m-%Y %H:%M:%S")


def _num(value) -> str:
    if value is None:
        return ""
    return f"{float(value):.2f}"


def _csv_row(lr: models.LorryReceipt) -> list:
    return [
        lr.lr_number,
        lr.booking_date.strftime("%d-%m-%Y"),
        lr.status,
        models.PAYMENT_MODE_CODES.get(lr.payment_type, lr.payment_type),
        lr.consignor_name,
        lr.consignor_gstin or "",
        lr.consignee_name,
        lr.consignee_gstin or "",
        lr.origin,
        lr.destination,
        lr.packages_count,
        _num(lr.actual_weight),
        _num(lr.freight_amount),
        lr.vehicle_number or "",
        lr.driver_name or "",
        lr.gst_invoice_number or "",
        lr.created_by.full_name if lr.created_by else "",
        _ist_value(lr.created_at),
    ]


def _csv_line(row: Iterable) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, delimiter=",", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n").writerow(row)
    return buffer.getvalue()


def export_rows(
    db: Session,
    company_id: int,
    period: PeriodRange,
    party_ids: Optional[List[int]] = None,
) -> Iterable[models.LorryReceipt]:
    query = _apply_filters(
        db.query(models.LorryReceipt).options(joinedload(models.LorryReceipt.created_by)),
        db,
        company_id,
        period,
        party_ids,
    ).order_by(models.LorryReceipt.created_at.asc(), models.LorryReceipt.id.asc())
    return query.yield_per(500)


def iter_csv(
    db: Session,
    company_id: int,
    period: PeriodRange,
    party_ids: Optional[List[int]] = None,
    include_totals: bool = False,
    totals: Optional[dict] = None,
) -> Iterable[str]:
    """Yield UTF-8 CSV text (with BOM) in small chunks for streaming."""
    yield "\ufeff" + _csv_line(CSV_HEADERS)
    for lr in export_rows(db, company_id, period, party_ids):
        yield _csv_line(_csv_row(lr))
    if include_totals:
        totals = totals or compute_summary(db, company_id, period, party_ids)
        yield _csv_line([
            "TOTALS",
            f"{totals['lr_count']} LRs",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            totals["total_packages"],
            _num(totals["total_weight"]),
            _num(totals["total_freight"]),
            "",
            "",
            "",
            "",
            "",
        ])
