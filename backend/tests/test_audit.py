import json

from app import models
from app.main import app
from conftest import create_party, lr_payload


def _latest(db_session, action):
    return (
        db_session.query(models.AuditLog)
        .filter(models.AuditLog.action == action)
        .order_by(models.AuditLog.id.desc())
        .first()
    )


def test_lr_audit_records_actor_and_before_after(client, db_session, auth, user):
    lr = client.post("/api/lrs/", json=lr_payload(consignor_name="Before Name")).json()

    created = _latest(db_session, "create_lr_draft")
    assert created is not None
    assert created.user_id == user.id
    assert created.entity_type == "lorry_receipt"
    assert created.entity_id == str(lr["id"])
    assert created.created_at is not None
    assert created.after_values["consignor_name"] == "Before Name"
    assert created.before_values is None

    resp = client.put(
        f"/api/lrs/{lr['id']}",
        json={"consignor_name": "After Name", "freight_amount": 1234.5},
    )
    assert resp.status_code == 200, resp.text
    updated = _latest(db_session, "update_lr")
    assert updated.user_id == user.id
    assert updated.before_values == {"consignor_name": "Before Name", "freight_amount": 5000.0}
    assert updated.after_values == {"consignor_name": "After Name", "freight_amount": 1234.5}

    assert client.post(f"/api/lrs/{lr['id']}/finalize").status_code == 200
    finalized = _latest(db_session, "finalize_lr")
    assert finalized.before_values["is_draft"] is True
    assert finalized.before_values["status"] == "Booked"
    assert finalized.after_values["is_draft"] is False

    assert client.post(f"/api/lrs/{lr['id']}/status", json={"new_status": "Dispatched"}).status_code == 200
    status_changed = _latest(db_session, "update_status")
    assert status_changed.before_values == {"status": "Booked"}
    assert status_changed.after_values == {"status": "Dispatched"}

    draft = client.post("/api/lrs/", json=lr_payload()).json()
    assert client.delete(f"/api/lrs/{draft['id']}").status_code == 204
    deleted = _latest(db_session, "delete_lr")
    assert deleted.before_values["id"] == draft["id"]
    assert deleted.before_values["lr_number"] == draft["lr_number"]
    assert deleted.after_values is None


def test_party_audit_records_before_after_and_actor(client, db_session, auth, user):
    party = create_party(client, name="Before Party")
    created = _latest(db_session, "create_party")
    assert created.user_id == user.id
    assert created.entity_type == "party"
    assert created.after_values["name"] == "Before Party"

    resp = client.put(f"/api/parties/{party['id']}", json={"name": "After Party"})
    assert resp.status_code == 200, resp.text
    updated = _latest(db_session, "update_party")
    assert updated.user_id == user.id
    assert updated.before_values == {"name": "Before Party"}
    assert updated.after_values == {"name": "After Party"}

    assert client.delete(f"/api/parties/{party['id']}").status_code == 204
    deleted = _latest(db_session, "delete_party")
    assert deleted.before_values["name"] == "After Party"


def test_csv_audit_records_actor_and_filters(client, db_session, auth, user):
    assert client.get("/api/summary/export.csv", params={"period": "today"}).status_code == 200
    audit = _latest(db_session, "export_csv")
    assert audit.user_id == user.id
    assert audit.entity_type == "lorry_receipt"
    details = json.loads(audit.details)
    assert details["filters"]["period"] == "today"
    assert details["filters"]["include_totals"] is False


def test_audit_logs_have_no_mutating_api():
    audit_paths = [
        route.path
        for route in app.routes
        if getattr(route, "path", "").startswith("/api/audit")
    ]
    assert audit_paths == []
