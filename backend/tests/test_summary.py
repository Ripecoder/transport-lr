import csv
import datetime as dt
import io

from sqlalchemy import func, or_

from app import models
from app.core.periods import db_utc, resolve_period, IST
from conftest import GSTIN_A, GSTIN_B, create_party, finalize, lr_payload


def _new_lr(client, **overrides):
    resp = client.post("/api/lrs/", json=lr_payload(**overrides))
    assert resp.status_code == 201, resp.text
    lr = resp.json()
    finalize(client, lr["id"])
    return lr


def _set_status(client, lr_id, status):
    resp = client.post(f"/api/lrs/{lr_id}/status", json={"new_status": status})
    assert resp.status_code == 200, resp.text


def _direct_aggregate(db, company_id, period, party_ids=None):
    q = db.query(models.LorryReceipt).filter(
        models.LorryReceipt.company_id == company_id,
        models.LorryReceipt.is_draft == False,  # noqa: E712
        models.LorryReceipt.created_at >= db_utc(period.start_utc, db),
        models.LorryReceipt.created_at <= db_utc(period.end_utc, db),
    )
    if party_ids:
        q = q.filter(
            or_(
                models.LorryReceipt.consignor_party_id.in_(party_ids),
                models.LorryReceipt.consignee_party_id.in_(party_ids),
            )
        )
    count, freight, packages, weight = q.with_entities(
        func.count(models.LorryReceipt.id),
        func.coalesce(func.sum(models.LorryReceipt.freight_amount), 0),
        func.coalesce(func.sum(models.LorryReceipt.packages_count), 0),
        func.coalesce(func.sum(models.LorryReceipt.actual_weight), 0),
    ).one()
    return int(count), float(freight), int(packages), float(weight)


def test_summary_matches_direct_aggregates(client, db_session, company, auth):
    a = create_party(client, name="Party A", gstin=GSTIN_A)
    b = create_party(client, name="Party B", gstin=GSTIN_B)

    lr1 = _new_lr(client, consignor_party_id=a["id"], consignee_party_id=b["id"], freight_amount=1000, packages_count=2, actual_weight=50)
    lr2 = _new_lr(client, consignor_party_id=b["id"], consignee_party_id=a["id"], freight_amount=2000, packages_count=3, actual_weight=60)
    lr3 = _new_lr(client, consignor_party_id=a["id"], freight_amount=3000, packages_count=4, actual_weight=70)
    lr4 = _new_lr(client, consignee_party_id=b["id"], freight_amount=4000, packages_count=5, actual_weight=80)

    _set_status(client, lr1["id"], "Delivered")
    _set_status(client, lr2["id"], "In Transit")
    _set_status(client, lr4["id"], "Delivery Exception")

    # An old LR outside the current month must be excluded.
    old = models.LorryReceipt(
        lr_number="LR-OLD-00001",
        booking_date=dt.date(2025, 1, 1),
        payment_type="Paid",
        consignor_name="Old Consignor",
        consignor_address="Old address",
        consignee_name="Old Consignee",
        consignee_address="Old address",
        origin="Pune",
        destination="Mumbai",
        goods_description="Old goods",
        packages_count=99,
        actual_weight=999,
        freight_amount=99999,
        is_draft=False,
        status="Delivered",
        company_id=company.id,
        created_by_id=user_id(db_session),
        created_at=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=400),
    )
    db_session.add(old)
    db_session.commit()

    resp = client.get("/api/summary", params={"period": "month"})
    assert resp.status_code == 200, resp.text
    data = resp.json()

    period = resolve_period("month")
    count, freight, packages, weight = _direct_aggregate(db_session, company.id, period)
    assert data["lr_count"] == count == 4
    assert data["total_freight"] == freight == 10000.0
    assert data["total_packages"] == packages == 14
    assert data["total_weight"] == weight == 260.0
    assert data["delivered_count"] == 1
    assert data["in_transit_count"] == 1
    assert data["exceptions_count"] == 1
    assert data["status_counts"]["Booked"] == 1
    assert data["date_range_label"].endswith("IST")


def test_summary_payment_mode_split_counts_and_freight(client, company, auth):
    _new_lr(client, payment_type="Paid", freight_amount=1000)
    _new_lr(client, payment_type="Paid", freight_amount=1500)
    _new_lr(client, payment_type="To Pay", freight_amount=2000)
    _new_lr(client, payment_type="To Be Billed", freight_amount=3000)

    data = client.get("/api/summary", params={"period": "today"}).json()

    assert data["payment_mode_counts"] == {"PAID": 2, "TO_PAY": 1, "TBB": 1}
    assert data["payment_mode_freight"] == {"PAID": 2500.0, "TO_PAY": 2000.0, "TBB": 3000.0}
    assert sum(data["payment_mode_counts"].values()) == data["lr_count"] == 4
    assert sum(data["payment_mode_freight"].values()) == data["total_freight"] == 7500.0

    rows = list(
        csv.reader(
            io.StringIO(
                client.get("/api/summary/export.csv", params={"period": "today"})
                .content.decode("utf-8-sig")
            )
        )
    )
    assert [row[3] for row in rows[1:]] == ["PAID", "PAID", "TO_PAY", "TBB"]


def test_party_filter_returns_union(client, company, auth):
    a = create_party(client, name="Party A", gstin=GSTIN_A)
    b = create_party(client, name="Party B", gstin=GSTIN_B)
    c = create_party(client, name="Party C", gstin="07LMNOP3456Q1Z8")

    _new_lr(client, consignor_party_id=a["id"], consignee_party_id=b["id"])
    _new_lr(client, consignor_party_id=b["id"], consignee_party_id=a["id"])
    _new_lr(client, consignor_party_id=a["id"], consignee_party_id=c["id"])
    _new_lr(client, consignor_party_id=c["id"], consignee_party_id=b["id"])

    both = client.get("/api/summary", params={"period": "today", "party_ids": f"{a['id']},{b['id']}"}).json()
    only_a = client.get("/api/summary", params={"period": "today", "party_ids": str(a["id"])}).json()
    only_c = client.get("/api/summary", params={"period": "today", "party_ids": str(c["id"])}).json()

    assert both["lr_count"] == 4  # union, not intersection (A+B intersect on zero)
    assert only_a["lr_count"] == 3
    assert only_c["lr_count"] == 2


def test_csv_export_matches_summary_and_is_utf8(client, db_session, company, auth):
    a = create_party(client, name="Rahul & Sons, Pune", gstin=GSTIN_A)
    _new_lr(
        client,
        consignor_name="Rahul & Sons, Pune",
        consignor_gstin=GSTIN_A,
        consignor_party_id=a["id"],
        consignee_name="श्री ट्रेडर्स",
    )
    _new_lr(client, consignor_name="Second, Party", consignee_name="Another Receiver")

    summary = client.get("/api/summary", params={"period": "today"}).json()

    # Totals are off by default: header + one row per LR, no TOTALS row.
    resp = client.get("/api/summary/export.csv", params={"period": "today"})
    assert resp.status_code == 200, resp.text
    assert resp.content.startswith(b"\xef\xbb\xbf")
    text = resp.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))

    assert rows[0][0] == "LR Number"
    assert rows[0][3] == "Payment Mode"
    assert rows[0][12] == "Freight Amount (₹)"
    assert len(rows) - 1 == summary["lr_count"]
    assert all(row[0] != "TOTALS" for row in rows)
    assert all(row[3] == "TO_PAY" for row in rows[1:])

    flat = [cell for row in rows for cell in row]
    assert "Rahul & Sons, Pune" in flat
    assert "श्री ट्रेडर्स" in flat

    assert "attachment" in resp.headers["content-disposition"]
    assert resp.headers["content-disposition"].endswith(".csv\"")
    assert resp.headers["x-row-count"] == str(summary["lr_count"])

    # Opt-in totals row keeps the same data rows and appends TOTALS.
    with_totals = client.get(
        "/api/summary/export.csv", params={"period": "today", "include_totals": "true"}
    )
    total_rows = list(csv.reader(io.StringIO(with_totals.content.decode("utf-8-sig"))))
    assert len(total_rows) - 2 == summary["lr_count"]
    assert total_rows[-1][0] == "TOTALS"
    assert total_rows[-1][10] == str(summary["total_packages"])
    assert total_rows[-1][12] == f"{summary['total_freight']:.2f}"

    explicit_off = client.get(
        "/api/summary/export.csv", params={"period": "today", "include_totals": "false"}
    )
    off_rows = list(csv.reader(io.StringIO(explicit_off.content.decode("utf-8-sig"))))
    assert len(off_rows) == len(rows)

    audit = (
        db_session.query(models.AuditLog)
        .filter(models.AuditLog.action == "export_csv")
        .order_by(models.AuditLog.id.desc())
        .first()
    )
    assert audit is not None
    assert f'"row_count": {summary["lr_count"]}' in audit.details


def test_summary_and_export_require_auth(client):
    assert client.get("/api/summary").status_code == 401
    assert client.get("/api/summary/export.csv").status_code == 401


def test_public_tracking_does_not_expose_party_details(client, auth):
    a = create_party(client, name="Private Party", gstin=GSTIN_A)
    lr = _new_lr(
        client,
        consignor_name="Private Party",
        consignor_phone="+91-99999 88888",
        consignor_gstin=GSTIN_A,
        consignor_party_id=a["id"],
    )
    token = client.get(f"/api/lrs/{lr['id']}").json()["tracking_token"]

    resp = client.get(f"/api/track/{token}")
    assert resp.status_code == 200
    body = resp.text
    assert GSTIN_A not in body
    assert "+91-99999 88888" not in body
    assert "Private Party" not in body
    data = resp.json()
    assert "consignor_gstin" not in data
    assert "consignee_gstin" not in data
    assert "consignor_party_id" not in data


def user_id(db_session):
    return db_session.query(models.User).first().id


def test_csv_row_count_equals_summary_for_same_party_filters(client, company, auth):
    a = create_party(client, name="Filter Party A", gstin=GSTIN_A)
    b = create_party(client, name="Filter Party B", gstin=GSTIN_B)

    _new_lr(client, consignor_party_id=a["id"], consignee_party_id=b["id"])
    _new_lr(client, consignor_party_id=b["id"], consignee_party_id=a["id"])
    _new_lr(client, consignor_party_id=a["id"])

    params = {"period": "today", "party_ids": f"{a['id']},{b['id']}"}
    summary = client.get("/api/summary", params=params).json()
    export = client.get("/api/summary/export.csv", params=params)
    rows = list(csv.reader(io.StringIO(export.content.decode("utf-8-sig"))))

    assert len(rows) - 1 == summary["lr_count"]
    assert export.headers["x-row-count"] == str(summary["lr_count"])


def test_logged_out_summary_and_export_are_401(client):
    assert client.get("/api/summary", params={"period": "today"}).status_code == 401
    assert client.get("/api/summary/export.csv", params={"period": "today"}).status_code == 401


def test_public_tracking_hides_consignor_and_consignee_contact_fields(client, auth):
    a = create_party(client, name="Public Consignor", gstin=GSTIN_A)
    b = create_party(client, name="Public Consignee", gstin=GSTIN_B)
    lr = _new_lr(
        client,
        consignor_name="Public Consignor",
        consignor_phone="+91-91111 11111",
        consignor_gstin=GSTIN_A,
        consignor_party_id=a["id"],
        consignee_name="Public Consignee",
        consignee_phone="+91-92222 22222",
        consignee_gstin=GSTIN_B,
        consignee_party_id=b["id"],
    )
    token = client.get(f"/api/lrs/{lr['id']}").json()["tracking_token"]

    resp = client.get(f"/api/track/{token}")
    assert resp.status_code == 200
    body = resp.text
    for secret in (
        GSTIN_A,
        GSTIN_B,
        "+91-91111 11111",
        "+91-92222 22222",
        "Public Consignor",
        "Public Consignee",
    ):
        assert secret not in body
    data = resp.json()
    for key in (
        "consignor_phone",
        "consignee_phone",
        "consignor_gstin",
        "consignee_gstin",
        "consignor_party_id",
        "consignee_party_id",
    ):
        assert key not in data
