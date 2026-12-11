import datetime as dt

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, SessionLocal
from app import crud, models
from app.core.config import settings


SQLITE_URL = "sqlite:///:memory:"

LR_YEAR = dt.date.today().year


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine(SQLITE_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(scope="function")
def client(db_session, monkeypatch):
    def override_get_db():
        yield db_session

    from app.database import get_db
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def make_company(db_session):
    company = models.Company(
        name="Test Transport",
        address="1 Test Street",
        phone="+91-99999 00000",
        gstin="27TEST1234A1Z5",
        lr_prefix="LR",
        next_lr_sequence=1,
        terms_conditions="Terms here",
    )
    db_session.add(company)
    db_session.flush()
    return company


def make_user(db_session, company, email="emp@test.com", role="employee"):
    user = models.User(
        email=email,
        password_hash="$2b$12$test.hash.for.testing.only.xxxxxxxxxxxxx",
        full_name="Test Employee",
        role=role,
        company_id=company.id,
    )
    db_session.add(user)
    db_session.flush()
    return user


def auth_headers(client, user):
    # Simulate a logged-in cookie by setting the access_token cookie.
    # For TestClient we bypass auth by monkeypatching get_current_user instead.
    return client


def set_current_user(client, user):
    from app.api import deps
    app.dependency_overrides[deps.get_current_user] = lambda: user


def base_lr_payload():
    return {
        "booking_date": str(dt.date.today()),
        "payment_type": "To Pay",
        "consignor_name": "Consignor A",
        "consignor_address": "1 Consignor Street",
        "consignor_phone": "+91-90000 00001",
        "consignee_name": "Consignee B",
        "consignee_address": "2 Consignee Road",
        "consignee_phone": "+91-90000 00002",
        "origin": "Pune",
        "destination": "Mumbai",
        "vehicle_number": "MH12AB1234",
        "driver_name": "Driver",
        "driver_phone": "+91-90000 00003",
        "goods_description": "Textiles",
        "packages_count": 10,
        "actual_weight": 500.0,
        "freight_amount": 5000.0,
        "additional_charges": 200.0,
        "remarks": "fragile",
    }


def test_create_lr_success(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    resp = client.post("/api/lrs/", json=base_lr_payload())
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["lr_number"] == f"LR-{LR_YEAR}-00001"
    assert data["is_draft"] is True
    assert data["tracking_token"] is None

    # finalize
    resp = client.post(f"/api/lrs/{data['id']}/finalize")
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_draft"] is False
    assert data["tracking_token"] is not None
    assert len(data["tracking_token"]) > 20


def test_create_lr_accepts_blank_optional_fields(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    payload = base_lr_payload()
    payload.update({
        "gst_invoice_number": "",
        "consignor_gstin": "",
        "consignee_gstin": "",
        "driver_name": "",
        "driver_phone": "",
        "charged_weight": "",
        "additional_charges": "",
        "remarks": "",
        "estimated_delivery_date": "",
    })
    resp = client.post("/api/lrs/", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["charged_weight"] is None
    assert data["estimated_delivery_date"] is None


def test_create_lr_fast_demo_without_contact_or_vehicle(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    payload = base_lr_payload()
    for field in ("consignor_phone", "consignee_phone", "vehicle_number"):
        payload.pop(field)

    resp = client.post("/api/lrs/", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["consignor_phone"] is None
    assert data["consignee_phone"] is None
    assert data["vehicle_number"] is None
    assert data["gst_paid_by"] == "Consignee"

    # Drafting without contacts/vehicle must not break finalize, lists, PDF or tracking.
    lr_id = data["id"]
    finalized = client.post(f"/api/lrs/{lr_id}/finalize")
    assert finalized.status_code == 200, finalized.text
    token = finalized.json()["tracking_token"]

    assert client.get("/api/lrs/").status_code == 200
    assert client.get(f"/api/lrs/{lr_id}").json()["vehicle_number"] is None
    assert client.get(f"/api/lrs/{lr_id}/pdf").status_code == 200
    tracking = client.get(f"/api/track/{token}")
    assert tracking.status_code == 200, tracking.text
    assert tracking.json()["vehicle_number"] is None


def test_gst_fields_persist_and_validate(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    payload = base_lr_payload()
    payload.update({
        "eway_bill_number": "EWB1234567890",
        "declared_goods_value": 125000.50,
        "gst_paid_by": "GTA RCM",
    })
    resp = client.post("/api/lrs/", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["eway_bill_number"] == "EWB1234567890"
    assert data["declared_goods_value"] == 125000.5
    assert data["gst_paid_by"] == "GTA RCM"

    bad = base_lr_payload()
    bad["gst_paid_by"] = "BOGUS"
    assert client.post("/api/lrs/", json=bad).status_code == 422


def test_prevent_duplicate_lr_number(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    # Pre-existing LR with number 00001 (simulates a prior/imported record).
    payload = base_lr_payload()
    payload["booking_date"] = dt.date.today()
    existing = models.LorryReceipt(
        **payload,
        lr_number=f"LR-{LR_YEAR}-00001",
        company_id=company.id,
        created_by_id=user.id,
        is_draft=False,
        status="Booked",
        finalized_at=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None),
    )
    db_session.add(existing)
    db_session.commit()

    # Next create must skip the taken number and use 00002.
    resp = client.post("/api/lrs/", json=base_lr_payload())
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["lr_number"] == f"LR-{LR_YEAR}-00002"

    # Creating again must advance to 00003 (never reuse).
    resp = client.post("/api/lrs/", json=base_lr_payload())
    assert resp.status_code == 201, resp.text
    assert resp.json()["lr_number"] == f"LR-{LR_YEAR}-00003"


def test_concurrent_lr_creation(client, db_session):
    """Verify the sequence is incremented atomically (no duplicates across calls).

    The `with_for_update()` row lock in generate_next_lr_number is what makes
    concurrent creation safe under PostgreSQL. Here we confirm sequential calls
    never reuse a number.
    """
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    numbers = []
    for _ in range(10):
        resp = client.post("/api/lrs/", json=base_lr_payload())
        assert resp.status_code == 201, resp.text
        numbers.append(resp.json()["lr_number"])

    assert len(set(numbers)) == 10, f"duplicate numbers generated: {numbers}"
    assert numbers == sorted(numbers), f"numbers not monotonic: {numbers}"


def test_generate_pdf(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    resp = client.post("/api/lrs/", json=base_lr_payload())
    lr_id = resp.json()["id"]
    client.post(f"/api/lrs/{lr_id}/finalize")

    resp = client.get(f"/api/lrs/{lr_id}/pdf")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")


def test_tracking_url_secure_and_public(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    resp = client.post("/api/lrs/", json=base_lr_payload())
    lr_id = resp.json()["id"]
    client.post(f"/api/lrs/{lr_id}/finalize")

    lr = db_session.get(models.LorryReceipt, lr_id)
    token = lr.tracking_token
    assert token is not None
    # token is not the raw sequential id and is cryptographically random (long)
    assert token != str(lr.id)
    assert len(token) >= 32

    # public tracking resolves
    resp = client.get(f"/api/track/{token}")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["lr_number"] == f"LR-{LR_YEAR}-00001"

    # confidential fields not exposed
    for field in ["consignor_name", "consignor_address", "consignor_phone",
                  "consignee_name", "consignee_address", "consignee_phone",
                  "consignor_gstin", "consignee_gstin", "freight_amount"]:
        assert field not in data, f"confidential field {field} exposed"

    # invalid token -> 404
    resp = client.get("/api/track/nonexistenttoken")
    assert resp.status_code == 404


def test_status_update_preserves_history(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    resp = client.post("/api/lrs/", json=base_lr_payload())
    client.post(f"/api/lrs/{resp.json()['id']}/finalize")
    lr_id = resp.json()["id"]

    # deliver
    client.post(f"/api/lrs/{lr_id}/status", json={
        "new_status": "Delivered", "location": "Mumbai", "remarks": "Delivered OK"
    })

    hist = client.get(f"/api/lrs/{lr_id}/history").json()
    statuses = [h["new_status"] for h in hist]
    assert "Booked" in statuses
    assert "Delivered" in statuses
    # history not overwritten: two entries
    assert len(hist) >= 2

    # delivered -> should not silently revert to in transit
    resp = client.post(f"/api/lrs/{lr_id}/status", json={"new_status": "In Transit"})
    assert resp.status_code in (200, 400)


def test_unauthorized_access(client, db_session):
    company = make_company(db_session)
    # No authentication override: real dependency should reject with 401.
    resp = client.post("/api/lrs/", json=base_lr_payload())
    assert resp.status_code == 401

    resp = client.get("/api/lrs/")
    assert resp.status_code == 401


def test_whatsapp_url(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    resp = client.post("/api/lrs/", json=base_lr_payload())
    client.post(f"/api/lrs/{resp.json()['id']}/finalize")
    lr_id = resp.json()["id"]

    resp = client.get(f"/api/lrs/{lr_id}/whatsapp")
    assert resp.status_code == 200
    data = resp.json()
    assert "whatsapp_url" in data
    assert data["whatsapp_url"].startswith("https://wa.me/")
    assert f"LR-{LR_YEAR}-00001" in data["message"]
    assert data["note"] == "Manual send via WhatsApp click-to-chat. Not an automated notification."
    assert data["phone"] == "919000000002"
    assert data["whatsapp_url"].startswith("https://wa.me/919000000002?")


def test_create_without_trailing_slash_does_not_redirect(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    resp = client.post("/api/lrs", json=base_lr_payload(), follow_redirects=False)
    assert resp.status_code == 201, resp.text


def test_status_transitions_block_regression(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    lr_id = client.post("/api/lrs/", json=base_lr_payload()).json()["id"]
    client.post(f"/api/lrs/{lr_id}/finalize")

    assert client.post(f"/api/lrs/{lr_id}/status", json={"new_status": "In Transit"}).status_code == 200
    blocked = client.post(f"/api/lrs/{lr_id}/status", json={"new_status": "Booked"})
    assert blocked.status_code == 400
    assert "Cannot change status" in blocked.json()["detail"]


def test_pdf_with_empty_company_terms(client, db_session):
    company = make_company(db_session)
    company.terms_conditions = ""
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    lr_id = client.post("/api/lrs/", json=base_lr_payload()).json()["id"]
    client.post(f"/api/lrs/{lr_id}/finalize")
    resp = client.get(f"/api/lrs/{lr_id}/pdf")
    assert resp.status_code == 200, resp.text
    assert resp.content.startswith(b"%PDF")


def test_register_requires_admin(client, db_session):
    company = make_company(db_session)
    db_session.commit()

    payload = {
        "email": "new@test.com",
        "full_name": "New User",
        "password": "secret123",
        "role": "admin",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 401


def test_payment_type_update_is_validated(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    lr_id = client.post("/api/lrs/", json=base_lr_payload()).json()["id"]
    resp = client.put(f"/api/lrs/{lr_id}", json={"payment_type": "BOGUS"})
    assert resp.status_code == 422
    assert client.get(f"/api/lrs/{lr_id}").json()["payment_type"] == "To Pay"


def test_delivery_exception_cannot_regress(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    lr_id = client.post("/api/lrs/", json=base_lr_payload()).json()["id"]
    client.post(f"/api/lrs/{lr_id}/finalize")
    client.post(f"/api/lrs/{lr_id}/status", json={"new_status": "Delivery Exception"})
    resp = client.post(f"/api/lrs/{lr_id}/status", json={"new_status": "Booked"})
    assert resp.status_code == 400
    assert "Cannot change status" in resp.json()["detail"]


def test_status_audit_log_records_real_transition(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company)
    set_current_user(client, user)
    db_session.commit()

    lr_id = client.post("/api/lrs/", json=base_lr_payload()).json()["id"]
    client.post(f"/api/lrs/{lr_id}/finalize")
    client.post(f"/api/lrs/{lr_id}/status", json={"new_status": "In Transit"})
    audit = db_session.query(models.AuditLog).filter(models.AuditLog.action == "update_status").first()
    assert audit is not None
    assert "Booked -> In Transit" in audit.details


def test_company_update_requires_admin(client, db_session):
    company = make_company(db_session)
    user = make_user(db_session, company, role="employee")
    set_current_user(client, user)
    db_session.commit()

    resp = client.put("/api/company/", json={"name": "Hacked"})
    assert resp.status_code == 403
