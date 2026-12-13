import datetime as dt

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app import models

GSTIN_A = "27ABCDE1234F1Z5"
GSTIN_B = "29PQRSX5678K1Z2"


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def company(db_session):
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
    db_session.commit()
    db_session.refresh(company)
    return company


@pytest.fixture(scope="function")
def user(db_session, company):
    user = models.User(
        email="admin@test.com",
        password_hash="$2b$12$test.hash.for.testing.only.xxxxxxxxxxxxx",
        full_name="Test Admin",
        role="admin",
        company_id=company.id,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def auth(client, user):
    from app.api import deps

    app.dependency_overrides[deps.get_current_user] = lambda: user
    return user


def party_payload(name="Acme Traders", gstin=GSTIN_A, city="Pune", **overrides):
    data = {
        "name": name,
        "address_line_1": "Plot 12, MIDC",
        "address_line_2": "Phase 2",
        "city": city,
        "state": "Maharashtra",
        "pincode": "411001",
        "phone": "+91-98000 11111",
        "gstin": gstin,
        "role_hint": "both",
    }
    data.update(overrides)
    return data


def create_party(client, **overrides):
    resp = client.post("/api/parties/", json=party_payload(**overrides))
    assert resp.status_code == 201, resp.text
    return resp.json()


def lr_payload(**overrides):
    data = {
        "booking_date": str(dt.date.today()),
        "payment_type": "To Pay",
        "consignor_name": "Consignor A",
        "consignor_address": "1 Consignor Street, Pune",
        "consignor_phone": "+91-90000 00001",
        "consignee_name": "Consignee B",
        "consignee_address": "2 Consignee Road, Mumbai",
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
    data.update(overrides)
    return data


def finalize(client, lr_id):
    resp = client.post(f"/api/lrs/{lr_id}/finalize")
    assert resp.status_code == 200, resp.text
    return resp.json()
