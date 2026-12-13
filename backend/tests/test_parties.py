from conftest import GSTIN_A, GSTIN_B, create_party, finalize, lr_payload, party_payload


def test_create_party_normalises_gstin(client, auth):
    payload = party_payload(gstin=" 27abcde1234f1z5 ")
    resp = client.post("/api/parties/", json=payload)
    assert resp.status_code == 201, resp.text
    assert resp.json()["gstin"] == GSTIN_A


def test_invalid_gstin_is_rejected(client, auth):
    resp = client.post("/api/parties/", json=party_payload(gstin="27ABC"))
    assert resp.status_code == 422, resp.text


def test_duplicate_gstin_is_blocked_with_clear_message(client, auth):
    create_party(client, name="First Party", gstin=GSTIN_A)
    resp = client.post("/api/parties/", json=party_payload(name="Second Party", gstin=GSTIN_A))
    assert resp.status_code == 409, resp.text
    detail = resp.json()["detail"]
    assert "First Party" in detail
    assert GSTIN_A in detail


def test_lr_snapshot_is_not_changed_by_party_edit(client, db_session, auth):
    party = create_party(client, name="Original Name", gstin=GSTIN_A)

    lr = client.post(
        "/api/lrs/",
        json=lr_payload(
            consignor_name=party["name"],
            consignor_address=party["address_line_1"],
            consignor_phone=party["phone"],
            consignor_gstin=party["gstin"],
            consignor_party_id=party["id"],
        ),
    ).json()

    resp = client.put(
        f"/api/parties/{party['id']}",
        json={"name": "Renamed Party", "phone": "+91-91111 22222"},
    )
    assert resp.status_code == 200, resp.text

    stored = client.get(f"/api/lrs/{lr['id']}").json()
    assert stored["consignor_name"] == "Original Name"
    assert stored["consignor_phone"] == party["phone"]
    assert stored["consignor_party_id"] == party["id"]

    refreshed = client.get(f"/api/parties/{party['id']}").json()
    assert refreshed["name"] == "Renamed Party"


def test_editing_lr_does_not_modify_party(client, auth):
    party = create_party(client, name="Master Party", gstin=GSTIN_A)
    lr = client.post(
        "/api/lrs/",
        json=lr_payload(consignor_name=party["name"], consignor_party_id=party["id"]),
    ).json()

    resp = client.put(f"/api/lrs/{lr['id']}", json={"consignor_name": "Edited On LR Only"})
    assert resp.status_code == 200, resp.text

    stored_party = client.get(f"/api/parties/{party['id']}").json()
    assert stored_party["name"] == "Master Party"


def test_save_party_from_existing_lr_snapshot(client, auth):
    lr = client.post("/api/lrs/", json=lr_payload()).json()
    assert lr["consignor_party_id"] is None

    resp = client.post(f"/api/lrs/{lr['id']}/party?role=consignor")
    assert resp.status_code == 200, resp.text
    party = resp.json()
    assert party["name"] == "Consignor A"
    assert party["role_hint"] == "consignor"

    linked = client.get(f"/api/lrs/{lr['id']}").json()
    assert linked["consignor_party_id"] == party["id"]

    again = client.post(f"/api/lrs/{lr['id']}/party?role=consignor")
    assert again.status_code == 409


def test_save_party_rejects_duplicate_gstin(client, auth):
    existing = create_party(client, name="Existing", gstin=GSTIN_A)
    lr = client.post("/api/lrs/", json=lr_payload(consignor_gstin=GSTIN_A)).json()

    resp = client.post(f"/api/lrs/{lr['id']}/party?role=consignor")
    assert resp.status_code == 409
    assert existing["name"] in resp.json()["detail"]


def test_party_with_lrs_cannot_be_hard_deleted_but_can_be_deactivated(client, auth):
    party = create_party(client, gstin=GSTIN_A)
    lr = client.post("/api/lrs/", json=lr_payload(consignor_party_id=party["id"])).json()

    resp = client.delete(f"/api/parties/{party['id']}")
    assert resp.status_code == 409
    assert "Deactivate" in resp.json()["detail"]

    deactivated = client.post(f"/api/parties/{party['id']}/deactivate")
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    listing = client.get("/api/parties/", params={"is_active": "false"}).json()
    assert any(p["id"] == party["id"] for p in listing["items"])

    activated = client.post(f"/api/parties/{party['id']}/activate")
    assert activated.status_code == 200
    assert activated.json()["is_active"] is True

    # LR still links to the party snapshot/reference
    assert client.get(f"/api/lrs/{lr['id']}").json()["consignor_party_id"] == party["id"]


def test_unused_party_can_be_deleted(client, auth):
    party = create_party(client, gstin=GSTIN_A)
    resp = client.delete(f"/api/parties/{party['id']}")
    assert resp.status_code == 204
    assert client.get(f"/api/parties/{party['id']}").status_code == 404


def test_party_search_matches_name_gstin_phone_city(client, auth):
    create_party(client, name="Alpha Logistics", gstin=GSTIN_A, city="Pune")
    create_party(client, name="Beta Movers", gstin=GSTIN_B, city="Mumbai", phone="+91-91234 56789")

    assert [p["name"] for p in client.get("/api/parties/search", params={"q": "alpha"}).json()] == ["Alpha Logistics"]
    assert [p["name"] for p in client.get("/api/parties/search", params={"q": GSTIN_B}).json()] == ["Beta Movers"]
    assert [p["name"] for p in client.get("/api/parties/search", params={"q": "56789"}).json()] == ["Beta Movers"]
    assert [p["name"] for p in client.get("/api/parties/search", params={"q": "Mumbai"}).json()] == ["Beta Movers"]


def test_party_search_respects_role_hint(client, auth):
    create_party(client, name="Only Sender", gstin=GSTIN_A, role_hint="consignor")
    create_party(client, name="Only Receiver", gstin=GSTIN_B, role_hint="consignee")

    senders = client.get("/api/parties/search", params={"role": "consignor"}).json()
    receivers = client.get("/api/parties/search", params={"role": "consignee"}).json()
    assert [p["name"] for p in senders] == ["Only Sender"]
    assert [p["name"] for p in receivers] == ["Only Receiver"]


def test_party_numbers_split_consignor_and_consignee(client, auth):
    a = create_party(client, name="Party A", gstin=GSTIN_A)
    b = create_party(client, name="Party B", gstin=GSTIN_B)

    first = client.post(
        "/api/lrs/",
        json=lr_payload(consignor_party_id=a["id"], consignee_party_id=b["id"], freight_amount=1000),
    ).json()
    second = client.post(
        "/api/lrs/",
        json=lr_payload(consignor_party_id=b["id"], consignee_party_id=a["id"], freight_amount=2000),
    ).json()
    finalize(client, first["id"])
    finalize(client, second["id"])

    numbers = client.get(f"/api/parties/{a['id']}/numbers", params={"period": "today"}).json()
    assert numbers["as_consignor"] == 1
    assert numbers["as_consignee"] == 1
    assert numbers["total"] == 2
    assert numbers["total_freight"] == 3000.0


def test_party_endpoints_require_auth(client):
    assert client.get("/api/parties/").status_code == 401
    assert client.get("/api/parties/search").status_code == 401
