import datetime as dt
import importlib
import os

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app import models, trial
from app.api import deps
from app.auth import get_password_hash
from app.core import config as config_module
from app.core.periods import IST
from app.database import engine as app_engine
from app.main import app
from conftest import lr_payload, party_payload

UTC = dt.timezone.utc


def _naive_utc(value: dt.datetime) -> dt.datetime:
    return value.astimezone(UTC).replace(tzinfo=None)


def _activate_trial(db_session, company, started_at: dt.datetime | None = None):
    started = started_at or _naive_utc(dt.datetime.now(UTC))
    company.subscription_status = "TRIAL"
    company.trial_started_at = started
    company.trial_ends_at = trial.compute_trial_ends_at(started)
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)
    return company


def _seed_lr(db_session, company, user, index, is_draft=False, tracking_token=None):
    lr = models.LorryReceipt(
        lr_number=f"SEED-{index:05d}",
        booking_date=dt.date.today(),
        payment_type="To Pay",
        gst_paid_by="Consignee",
        consignor_name="Seed Consignor",
        consignor_address="Seed consignor address",
        consignor_phone="+91-90000 00001",
        consignee_name="Seed Consignee",
        consignee_address="Seed consignee address",
        consignee_phone="+91-90000 00002",
        origin="Pune",
        destination="Mumbai",
        vehicle_number="MH12AB1234",
        goods_description="Seed goods",
        packages_count=1,
        actual_weight=1.0,
        freight_amount=100.0,
        is_draft=is_draft,
        status="Booked",
        tracking_token=tracking_token,
        finalized_at=None if is_draft else _naive_utc(dt.datetime.now(UTC)),
        company_id=company.id,
        created_by_id=user.id,
    )
    db_session.add(lr)
    db_session.commit()
    db_session.refresh(lr)
    return lr


def test_first_successful_login_starts_trial_once(client, db_session, company, user):
    user.password_hash = get_password_hash("secret123")
    db_session.add(user)
    db_session.commit()
    assert company.trial_started_at is None

    first = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "secret123"},
    )
    assert first.status_code == 200, first.text

    db_session.expire_all()
    company_db = db_session.get(models.Company, company.id)
    first_started = company_db.trial_started_at
    first_ends = company_db.trial_ends_at
    assert first_started is not None
    assert first_ends == trial.compute_trial_ends_at(first_started)
    assert company_db.subscription_status == "TRIAL"

    second = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "secret123"},
    )
    assert second.status_code == 200, second.text

    db_session.expire_all()
    company_db = db_session.get(models.Company, company.id)
    assert company_db.trial_started_at == first_started
    assert company_db.trial_ends_at == first_ends
    assert (
        db_session.query(models.AuditLog)
        .filter(models.AuditLog.action == "start_trial")
        .count()
        == 1
    )


def test_trial_expires_at_end_of_seventh_ist_day(db_session, company):
    started_ist = dt.datetime(2026, 12, 5, 23, 50, tzinfo=IST)
    started_utc = _naive_utc(started_ist)
    _activate_trial(db_session, company, started_at=started_utc)

    expected_utc = dt.datetime(2026, 12, 11, 18, 29, 59)
    assert trial.compute_trial_ends_at(started_utc) == expected_utc

    at_last_second = trial.get_trial_state(
        db_session,
        company,
        now=dt.datetime(2026, 12, 11, 23, 59, 59, tzinfo=IST),
    )
    assert at_last_second.is_blocked is False
    assert at_last_second.days_left == 1

    next_midnight = trial.get_trial_state(
        db_session,
        company,
        now=dt.datetime(2026, 12, 12, 0, 0, 0, tzinfo=IST),
    )
    assert next_midnight.is_blocked is True
    assert next_midnight.blocked_code == trial.TRIAL_EXPIRED
    assert next_midnight.days_left == 0


def test_fifteenth_finalized_lr_allowed_and_sixteenth_blocked(
    client, db_session, auth, company, user
):
    _activate_trial(db_session, company)
    for index in range(1, 15):
        _seed_lr(db_session, company, user, index, is_draft=False)
    _seed_lr(db_session, company, user, 99, is_draft=True)

    state = trial.get_trial_state(db_session, company)
    assert state.finalized_lr_count == 14
    assert state.remaining_lrs == 1

    created = client.post("/api/lrs/", json=lr_payload())
    assert created.status_code == 201, created.text
    finalized = client.post(f"/api/lrs/{created.json()['id']}/finalize")
    assert finalized.status_code == 200, finalized.text
    assert trial.finalized_lr_count(db_session, company.id) == 15

    blocked = client.post("/api/lrs/", json=lr_payload())
    assert blocked.status_code == 403, blocked.text
    detail = blocked.json()["detail"]
    assert detail["code"] == trial.LR_LIMIT_REACHED
    assert detail["message"] == trial.TRIAL_BLOCKED_MESSAGE


@pytest.mark.parametrize(
    ("blocked_status", "expected_code"),
    [
        ("EXPIRED", trial.TRIAL_EXPIRED),
        ("SUSPENDED", trial.SUBSCRIPTION_SUSPENDED),
    ],
)
def test_blocked_company_keeps_existing_data_and_actions_open(
    client,
    db_session,
    auth,
    company,
    user,
    blocked_status,
    expected_code,
):
    started = _naive_utc(dt.datetime.now(UTC)) - dt.timedelta(days=10)
    _activate_trial(db_session, company, started_at=started)
    finalized = _seed_lr(
        db_session,
        company,
        user,
        1,
        is_draft=False,
        tracking_token=models.generate_tracking_token(),
    )
    draft = _seed_lr(db_session, company, user, 2, is_draft=True)

    if blocked_status == "SUSPENDED":
        company.subscription_status = "SUSPENDED"
    else:
        company.trial_ends_at = _naive_utc(dt.datetime.now(UTC)) - dt.timedelta(days=1)
    db_session.add(company)
    db_session.commit()

    create_blocked = client.post("/api/lrs/", json=lr_payload())
    assert create_blocked.status_code == 403
    assert create_blocked.json()["detail"]["code"] == expected_code
    assert create_blocked.json()["detail"]["message"] == trial.TRIAL_BLOCKED_MESSAGE

    finalize_blocked = client.post(f"/api/lrs/{draft.id}/finalize")
    assert finalize_blocked.status_code == 403
    assert finalize_blocked.json()["detail"]["code"] == expected_code

    assert client.get("/api/lrs/").status_code == 200
    assert client.get("/api/dashboard/stats").status_code == 200
    assert client.get(f"/api/lrs/{finalized.id}/pdf").status_code == 200
    assert client.get("/api/summary/export.csv", params={"period": "month"}).status_code == 200
    assert client.get(f"/api/track/{finalized.tracking_token}").status_code == 200
    assert client.post("/api/parties/", json=party_payload()).status_code == 201

    status_update = client.post(
        f"/api/lrs/{finalized.id}/status",
        json={"new_status": "Dispatched"},
    )
    assert status_update.status_code == 200, status_update.text


def test_active_subscription_has_no_trial_limits(client, db_session, auth, company, user):
    company.subscription_status = "ACTIVE"
    company.trial_started_at = _naive_utc(dt.datetime.now(UTC)) - dt.timedelta(days=30)
    company.trial_ends_at = _naive_utc(dt.datetime.now(UTC)) - dt.timedelta(days=20)
    db_session.add(company)
    db_session.commit()
    for index in range(1, 21):
        _seed_lr(db_session, company, user, index, is_draft=False)

    state = trial.get_trial_state(db_session, company)
    assert state.is_blocked is False

    created = client.post("/api/lrs/", json=lr_payload())
    assert created.status_code == 201, created.text
    finalized = client.post(f"/api/lrs/{created.json()['id']}/finalize")
    assert finalized.status_code == 200, finalized.text


def test_admin_trial_extension_requires_reason_and_audits_values(
    client, db_session, auth, company, user
):
    past = _naive_utc(dt.datetime.now(UTC)) - dt.timedelta(days=2)
    _activate_trial(db_session, company, started_at=past - dt.timedelta(days=6))
    company.trial_ends_at = past
    db_session.add(company)
    db_session.commit()
    old_end = company.trial_ends_at

    future_ist = dt.datetime.now(IST) + dt.timedelta(days=3)
    missing_reason = client.post(
        "/api/subscription/trial/extend",
        json={"trial_ends_at": future_ist.isoformat()},
    )
    assert missing_reason.status_code == 422

    blank_reason = client.post(
        "/api/subscription/trial/extend",
        json={"trial_ends_at": future_ist.isoformat(), "reason": "   "},
    )
    assert blank_reason.status_code == 422

    response = client.post(
        "/api/subscription/trial/extend",
        json={
            "trial_ends_at": future_ist.isoformat(),
            "reason": "Customer support extension",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["is_blocked"] is False

    expected_utc = _naive_utc(future_ist)
    db_session.expire_all()
    company_db = db_session.get(models.Company, company.id)
    assert company_db.trial_ends_at == expected_utc

    log = (
        db_session.query(models.AuditLog)
        .filter(models.AuditLog.action == "extend_trial")
        .one()
    )
    assert log.user_id == user.id
    assert log.details == "Customer support extension"
    assert log.before_values["trial_ends_at"] == old_end.isoformat()
    assert log.after_values["trial_ends_at"] == expected_utc.isoformat()


def test_admin_trial_extension_rejects_non_admin(client, db_session, company, user):
    employee = models.User(
        email="employee@test.com",
        password_hash="unused",
        full_name="Test Employee",
        role="employee",
        company_id=company.id,
    )
    db_session.add(employee)
    db_session.commit()
    app.dependency_overrides[deps.get_current_user] = lambda: employee

    response = client.post(
        "/api/subscription/trial/extend",
        json={
            "trial_ends_at": (dt.datetime.now(IST) + dt.timedelta(days=2)).isoformat(),
            "reason": "Attempt by employee",
        },
    )
    assert response.status_code == 403


def test_start_trial_is_atomic_across_sessions(db_engine, db_session, company):
    now = dt.datetime(2026, 12, 5, 18, 20, tzinfo=UTC).replace(tzinfo=None)
    Session = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    first_session = Session()
    second_session = Session()
    try:
        assert trial.start_trial_on_login(first_session, company.id, now=now) is True
        first_session.commit()
        assert (
            trial.start_trial_on_login(
                second_session,
                company.id,
                now=now + dt.timedelta(seconds=1),
            )
            is False
        )
        second_session.commit()
    finally:
        first_session.close()
        second_session.close()

    db_session.expire_all()
    company_db = db_session.get(models.Company, company.id)
    assert company_db.trial_started_at == now


def test_trial_ends_at_round_trips_as_utc(db_session, company):
    started_utc = _naive_utc(dt.datetime(2026, 12, 5, 23, 50, tzinfo=UTC))
    _activate_trial(db_session, company, started_at=started_utc)
    expected_ends = trial.compute_trial_ends_at(started_utc)

    db_session.expire_all()
    company_db = db_session.get(models.Company, company.id)
    assert company_db.trial_started_at == started_utc
    assert company_db.trial_ends_at == expected_ends


def test_real_database_engine_applies_postgresql_timezone_utc(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg2://ripecoder@127.0.0.1:5432/transport_lr_copy",
    )
    importlib.reload(config_module)
    importlib.reload(__import__("app.database", fromlist=["engine"]))
    import app.database as database_module

    eng = database_module.engine
    assert eng.url.get_backend_name() == "postgresql"
    with eng.connect() as conn:
        tz = conn.execute(text("SHOW timezone")).scalar()
    assert tz == "UTC"
