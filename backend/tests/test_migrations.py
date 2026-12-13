import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


HEAD_REVISION = "c7a1e9f4b2d3"
PRE_TRIAL_REVISION = "f2b8d6a1c940"
PRE_AUDIT_REVISION = "d3b7c9e1a4f2"


def _run_alembic(action, db_url):
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *action],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def _start_app(db_url):
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    code = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "with TestClient(app) as client:\n"
        "    response = client.get('/health')\n"
        "    assert response.status_code == 200, response.text\n"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def _scalar(db_path, sql):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(sql).fetchone()[0]
    finally:
        conn.close()


def _columns(db_path, table):
    conn = sqlite3.connect(db_path)
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    finally:
        conn.close()


def _tables(db_path):
    conn = sqlite3.connect(db_path)
    try:
        return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def test_migrations_upgrade_and_downgrade_on_sqlite(tmp_path):
    db_path = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_path}"

    up = _run_alembic(["upgrade", "head"], db_url)
    assert up.returncode == 0, up.stderr

    tables = _tables(db_path)
    assert "parties" in tables
    assert "lorry_receipts" in tables
    columns = _columns(db_path, "lorry_receipts")
    assert {"consignor_party_id", "consignee_party_id"}.issubset(columns)
    assert {"before_values", "after_values"}.issubset(_columns(db_path, "audit_logs"))
    assert {
        "subscription_status",
        "trial_started_at",
        "trial_ends_at",
        "trial_lr_limit",
    }.issubset(_columns(db_path, "companies"))

    down = _run_alembic(["downgrade", "base"], db_url)
    assert down.returncode == 0, down.stderr
    assert "parties" not in _tables(db_path)
    assert "consignor_party_id" not in _columns(db_path, "lorry_receipts")
    assert "subscription_status" not in _columns(db_path, "companies")


def _seed_pre_audit_db(db_path):
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO companies (id, name, address, phone, gstin) VALUES (1, ?, ?, ?, ?)",
            ("Old Transport", "Old address", "+91-90000 00000", "27OLDCO1234A1Z5"),
        )
        conn.execute(
            "INSERT INTO users (id, company_id, email, password_hash, full_name) VALUES (1, 1, ?, ?, ?)",
            ("old@example.com", "hash", "Old Admin"),
        )
        conn.execute(
            "INSERT INTO parties (id, company_id, name, address_line_1, gstin) VALUES (1, 1, ?, ?, ?)",
            ("Old Party", "Old party address", "27OLDPA1234A1Z5"),
        )
        conn.execute(
            "INSERT INTO lorry_receipts ("
            "id, lr_number, booking_date, payment_type, consignor_name, consignor_address, "
            "consignor_phone, consignee_name, consignee_address, consignee_phone, origin, "
            "destination, vehicle_number, goods_description, packages_count, actual_weight, "
            "freight_amount, company_id, created_by_id, consignor_party_id"
            ") VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, 1)",
            (
                "LR-OLD-00001",
                "2026-12-01",
                "To Pay",
                "Old Party",
                "Old party address",
                "+91-90000 00001",
                "Old Consignee",
                "Old consignee address",
                "+91-90000 00002",
                "Pune",
                "Mumbai",
                "MH12AB1234",
                "Old goods",
                5,
                100.0,
                1500.0,
            ),
        )
        conn.execute(
            "INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details) "
            "VALUES (1, 'legacy_action', 'lorry_receipt', '1', 'legacy detail')"
        )
        conn.commit()
    finally:
        conn.close()


def test_app_startup_migrates_pre_head_db_with_existing_data(tmp_path):
    db_path = tmp_path / "pre_head.db"
    db_url = f"sqlite:///{db_path}"

    upgrade = _run_alembic(["upgrade", PRE_AUDIT_REVISION], db_url)
    assert upgrade.returncode == 0, upgrade.stderr
    _seed_pre_audit_db(db_path)
    assert "before_values" not in _columns(db_path, "audit_logs")

    started = _start_app(db_url)
    assert started.returncode == 0, started.stderr + started.stdout

    assert {"before_values", "after_values"}.issubset(_columns(db_path, "audit_logs"))
    assert {"subscription_status", "trial_started_at", "trial_ends_at", "trial_lr_limit"}.issubset(
        _columns(db_path, "companies")
    )
    assert _scalar(db_path, "SELECT version_num FROM alembic_version") == HEAD_REVISION
    assert _scalar(db_path, "SELECT COUNT(*) FROM lorry_receipts WHERE lr_number = 'LR-OLD-00001'") == 1
    assert _scalar(db_path, "SELECT subscription_status FROM companies WHERE id = 1") == "TRIAL"
    assert _scalar(db_path, "SELECT COUNT(*) FROM parties WHERE name = 'Old Party'") == 1
    assert _scalar(db_path, "SELECT COUNT(*) FROM audit_logs WHERE details = 'legacy detail'") == 1

    restarted = _start_app(db_url)
    assert restarted.returncode == 0, restarted.stderr + restarted.stdout
    assert _scalar(db_path, "SELECT COUNT(*) FROM lorry_receipts WHERE lr_number = 'LR-OLD-00001'") == 1
    assert _scalar(db_path, "SELECT version_num FROM alembic_version") == HEAD_REVISION


def test_app_startup_creates_and_stamps_a_fresh_db(tmp_path):
    db_path = tmp_path / "fresh.db"
    db_url = f"sqlite:///{db_path}"

    started = _start_app(db_url)
    assert started.returncode == 0, started.stderr + started.stdout

    assert "audit_logs" in _tables(db_path)
    assert {"before_values", "after_values"}.issubset(_columns(db_path, "audit_logs"))
    assert {"subscription_status", "trial_started_at", "trial_ends_at", "trial_lr_limit"}.issubset(
        _columns(db_path, "companies")
    )
    assert _scalar(db_path, "SELECT version_num FROM alembic_version") == HEAD_REVISION
    assert _scalar(db_path, "SELECT COUNT(*) FROM companies") >= 1
    assert _scalar(db_path, "SELECT subscription_status FROM companies LIMIT 1") == "TRIAL"
    assert _scalar(db_path, "SELECT trial_lr_limit FROM companies LIMIT 1") == 15

