"""Phase 6 tests for Lost & Found reporting, claims, protected chat, and dispute resolution."""

from io import BytesIO

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_lost_found_claim_verification_protected_chat_and_resolution(client, seed_users):
    finder_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    owner_token = _login(client, seed_users["student_email"], "Campus@1234")
    outsider_token = _login(client, seed_users["hod_email"], "Campus@1234")

    # Finder posts a FOUND item with image and verification prompt
    create_resp = client.post(
        "/api/v1/lost-found/",
        headers=_auth(finder_token),
        data={
            "report_type": "FOUND",
            "item_name": "Black Scientific Calculator",
            "description": "Casio fx-991EX found on desk",
            "category": "ELECTRONICS",
            "incident_date": "2026-12-18",
            "location_hint": "Main Auditorium Row 4",
            "verification_prompt": "What initials are engraved on the back cover?",
            "image": (BytesIO(VALID_PNG_BYTES), "calc.png"),
        },
        content_type="multipart/form-data",
    )
    assert create_resp.status_code == 201
    item = create_resp.get_json()["data"]["item"]
    assert "email" not in item
    assert "phone" not in item
    item_id = item["id"]

    # Reporter cannot claim their own report
    assert (
        client.post(
            f"/api/v1/lost-found/{item_id}/claims",
            headers=_auth(finder_token),
            json={"verification_answer": "Self claim"},
        ).status_code
        == 400
    )

    # Owner submits verification answer -> item moves to CLAIM_PENDING
    claim_resp = client.post(
        f"/api/v1/lost-found/{item_id}/claims",
        headers=_auth(owner_token),
        json={"verification_answer": "Engraved 'AS' and blue tape inside cover"},
    )
    assert claim_resp.status_code == 201
    claim_id = claim_resp.get_json()["data"]["claim"]["id"]
    assert claim_resp.get_json()["data"]["claim"]["item_status"] == "CLAIM_PENDING"

    # Finder verifies claim
    verify_resp = client.post(
        f"/api/v1/lost-found/claims/{claim_id}/decide",
        headers=_auth(finder_token),
        json={"action": "VERIFY", "decision_note": "Matches engraving"},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.get_json()["data"]["claim"]["status"] == "VERIFIED"

    # Protected messaging works between finder and owner, but outsider is blocked (403)
    msg_ok = client.post(
        f"/api/v1/lost-found/claims/{claim_id}/messages",
        headers=_auth(finder_token),
        json={"body": "I left it at the CSE department office for pickup."},
    )
    assert msg_ok.status_code == 201

    assert (
        client.get(
            f"/api/v1/lost-found/claims/{claim_id}/messages",
            headers=_auth(outsider_token),
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/lost-found/claims/{claim_id}/messages",
            headers=_auth(outsider_token),
            json={"body": "Snooping"},
        ).status_code
        == 403
    )

    msgs_owner = client.get(
        f"/api/v1/lost-found/claims/{claim_id}/messages",
        headers=_auth(owner_token),
    )
    assert msgs_owner.status_code == 200
    assert len(msgs_owner.get_json()["data"]["messages"]) == 1

    # Finder marks item resolved
    res_resp = client.post(
        f"/api/v1/lost-found/claims/{claim_id}/resolve",
        headers=_auth(finder_token),
    )
    assert res_resp.status_code == 200
    assert res_resp.get_json()["data"]["claim"]["status"] == "RESOLVED"
    assert res_resp.get_json()["data"]["claim"]["item_status"] == "RESOLVED"


def test_suspicious_claim_flagging_and_admin_dispute_resolution(client, seed_users):
    reporter_token = _login(client, seed_users["student_email"], "Campus@1234")
    claimant_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    item_id = client.post(
        "/api/v1/lost-found/",
        headers=_auth(reporter_token),
        json={
            "report_type": "FOUND",
            "item_name": "USB-C Charger",
            "description": "65W white charger",
            "category": "ELECTRONICS",
            "incident_date": "2026-12-18",
            "location_hint": "Library 2nd Floor",
        },
    ).get_json()["data"]["item"]["id"]

    claim_id = client.post(
        f"/api/v1/lost-found/{item_id}/claims",
        headers=_auth(claimant_token),
        json={"verification_answer": "It is definitely mine trust me"},
    ).get_json()["data"]["claim"]["id"]

    flag_resp = client.post(
        f"/api/v1/lost-found/claims/{claim_id}/flag",
        headers=_auth(reporter_token),
        json={"reason": "Claimant could not identify serial sticker"},
    )
    assert flag_resp.status_code == 200
    assert flag_resp.get_json()["data"]["claim"]["is_suspicious"] is True
    assert flag_resp.get_json()["data"]["claim"]["item_status"] == "DISPUTED"

    # HOD cannot resolve admin disputes
    assert (
        client.get("/api/v1/lost-found/admin/disputes", headers=_auth(hod_token)).status_code
        == 403
    )

    # Admin dismisses suspicious claim and restores item to OPEN
    resolve_resp = client.post(
        f"/api/v1/lost-found/admin/disputes/{claim_id}/resolve",
        headers=_auth(admin_token),
        json={"action": "DISMISS_CLAIM", "note": "Suspicious claim dismissed"},
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.get_json()["data"]["claim"]["status"] == "REJECTED"
    assert resolve_resp.get_json()["data"]["claim"]["item_status"] == "OPEN"
