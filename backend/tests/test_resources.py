"""Phase 5 tests for Resource Exchange listings, uploads, requests, returns, and moderation."""

from io import BytesIO

# Minimal valid 1x1 PNG bytes for testing image upload validation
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


def test_create_listing_with_image_and_reject_spoofed_image(client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")

    # Spoofed .png with text bytes must be rejected
    bad_resp = client.post(
        "/api/v1/resources/",
        headers=_auth(student_token),
        data={
            "title": "Fake Image Book",
            "description": "Testing spoofed upload",
            "category": "BOOKS",
            "condition": "GOOD",
            "preference": "LEND",
            "image": (BytesIO(b"not a real png"), "spoof.png"),
        },
        content_type="multipart/form-data",
    )
    assert bad_resp.status_code == 400
    assert bad_resp.get_json()["error"]["code"] == "INVALID_IMAGE_CONTENT"

    # Valid PNG upload succeeds and serves only to authenticated users
    ok_resp = client.post(
        "/api/v1/resources/",
        headers=_auth(student_token),
        data={
            "title": "Operating Systems Textbook",
            "description": "Silberschatz 10th edition",
            "category": "BOOKS",
            "condition": "LIKE_NEW",
            "preference": "LEND",
            "pickup_location": "CSE Block Lobby",
            "image": (BytesIO(VALID_PNG_BYTES), "os_book.png"),
        },
        content_type="multipart/form-data",
    )
    assert ok_resp.status_code == 201
    listing = ok_resp.get_json()["data"]["listing"]
    assert listing["image_url"] is not None

    # Unauthenticated image fetch blocked; authenticated fetch succeeds
    assert client.get(listing["image_url"]).status_code == 401
    img_resp = client.get(listing["image_url"], headers=_auth(student_token))
    assert img_resp.status_code == 200
    assert img_resp.data == VALID_PNG_BYTES


def test_full_borrow_approve_and_return_lifecycle(client, seed_users):
    owner_token = _login(client, seed_users["student_email"], "Campus@1234")
    borrower_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    other_token = _login(client, seed_users["hod_email"], "Campus@1234")

    create_resp = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_token),
        json={
            "title": "Arduino Uno Kit",
            "description": "Includes breadboard and jumper wires",
            "category": "ELECTRONICS",
            "condition": "GOOD",
            "preference": "LEND",
        },
    )
    assert create_resp.status_code == 201
    listing_id = create_resp.get_json()["data"]["listing"]["id"]

    # Owner cannot request own item
    self_req = client.post(
        f"/api/v1/resources/{listing_id}/requests",
        headers=_auth(owner_token),
        json={"message": "Borrowing my own kit"},
    )
    assert self_req.status_code == 400
    assert self_req.get_json()["error"]["code"] == "SELF_REQUEST_NOT_ALLOWED"

    # Non-owner cannot edit listing
    non_owner_edit = client.patch(
        f"/api/v1/resources/{listing_id}",
        headers=_auth(borrower_token),
        json={"title": "Hacked"},
    )
    assert non_owner_edit.status_code == 403

    # Borrower and another user submit requests
    req1 = client.post(
        f"/api/v1/resources/{listing_id}/requests",
        headers=_auth(borrower_token),
        json={"message": "Need for lab demo", "proposed_return_date": "2026-12-28"},
    )
    assert req1.status_code == 201
    req1_id = req1.get_json()["data"]["request"]["id"]

    # Duplicate active request prevented
    dup_req = client.post(
        f"/api/v1/resources/{listing_id}/requests",
        headers=_auth(borrower_token),
        json={"message": "Duplicate"},
    )
    assert dup_req.status_code == 409

    req2 = client.post(
        f"/api/v1/resources/{listing_id}/requests",
        headers=_auth(other_token),
        json={"message": "Also interested"},
    )
    assert req2.status_code == 201
    req2_id = req2.get_json()["data"]["request"]["id"]

    # Non-owner cannot approve
    assert (
        client.post(
            f"/api/v1/resources/requests/{req1_id}/decide",
            headers=_auth(borrower_token),
            json={"action": "APPROVE"},
        ).status_code
        == 403
    )

    # Owner approves req1 -> listing becomes LENT_OUT, req2 auto-rejected, contact info visible
    approve_resp = client.post(
        f"/api/v1/resources/requests/{req1_id}/decide",
        headers=_auth(owner_token),
        json={"action": "APPROVE", "response_note": "Meet at CSE lab at 2 PM"},
    )
    assert approve_resp.status_code == 200
    approved_data = approve_resp.get_json()["data"]["request"]
    assert approved_data["status"] == "APPROVED"
    assert approved_data["listing_status"] == "LENT_OUT"
    assert approved_data["requester_email"] == seed_users["lecturer_email"]

    # Competing request was rejected
    hod_reqs = client.get("/api/v1/resources/requests/mine", headers=_auth(other_token)).get_json()[
        "data"
    ]["requests"]
    assert next(r for r in hod_reqs if r["id"] == req2_id)["status"] == "REJECTED"

    # Owner marks req1 as returned -> listing becomes AVAILABLE again
    ret_resp = client.post(
        f"/api/v1/resources/requests/{req1_id}/return",
        headers=_auth(owner_token),
    )
    assert ret_resp.status_code == 200
    assert ret_resp.get_json()["data"]["request"]["status"] == "RETURNED"

    listing_after = client.get(
        f"/api/v1/resources/{listing_id}", headers=_auth(owner_token)
    ).get_json()["data"]["listing"]
    assert listing_after["status"] == "AVAILABLE"


def test_report_and_admin_moderation_rbac(client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    listing_id = client.post(
        "/api/v1/resources/",
        headers=_auth(student_token),
        json={
            "title": "Suspicious Item",
            "description": "Inappropriate listing text",
            "category": "OTHER",
            "condition": "FAIR",
            "preference": "GIVE_AWAY",
        },
    ).get_json()["data"]["listing"]["id"]

    rep_resp = client.post(
        f"/api/v1/resources/{listing_id}/report",
        headers=_auth(hod_token),
        json={"reason": "Not an educational item"},
    )
    assert rep_resp.status_code == 201
    report_id = rep_resp.get_json()["data"]["report"]["id"]

    # HOD cannot access admin moderation endpoints
    assert (
        client.get("/api/v1/resources/admin/reports", headers=_auth(hod_token)).status_code == 403
    )

    # Admin resolves report and removes listing
    resolve_resp = client.post(
        f"/api/v1/resources/admin/reports/{report_id}/resolve",
        headers=_auth(admin_token),
        json={
            "status": "RESOLVED",
            "resolution_note": "Removed by admin moderation",
            "remove_listing": True,
        },
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.get_json()["data"]["report"]["listing_status"] == "REMOVED"

    # Removed listing is hidden from normal student browse
    browse = client.get("/api/v1/resources/", headers=_auth(hod_token)).get_json()["data"][
        "listings"
    ]
    assert all(item["id"] != listing_id for item in browse)


def test_resource_request_exposes_listing_preference_for_all_types_and_removed(
    app, client, seed_users
):
    from app.models.resource import ResourceRequest, ResourceRequestStatus

    owner_token = _login(client, seed_users["student_email"], "Campus@1234")
    requester_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    for pref in ("LEND", "EXCHANGE", "GIVE_AWAY"):
        listing_id = client.post(
            "/api/v1/resources/",
            headers=_auth(owner_token),
            json={
                "title": f"{pref} Item",
                "description": f"Testing preference {pref}",
                "category": "BOOKS",
                "condition": "GOOD",
                "preference": pref,
            },
        ).get_json()["data"]["listing"]["id"]

        created_req = client.post(
            f"/api/v1/resources/{listing_id}/requests",
            headers=_auth(requester_token),
            json={"message": f"Requesting {pref} item"},
        )
        assert created_req.status_code == 201
        req_data = created_req.get_json()["data"]["request"]
        assert req_data["listing_preference"] == pref
        req_id = req_data["id"]

        mine_reqs = client.get(
            "/api/v1/resources/requests/mine", headers=_auth(requester_token)
        ).get_json()["data"]["requests"]
        assert next(r for r in mine_reqs if r["id"] == req_id)["listing_preference"] == pref

        inc_reqs = client.get(
            "/api/v1/resources/requests/incoming", headers=_auth(owner_token)
        ).get_json()["data"]["requests"]
        assert next(r for r in inc_reqs if r["id"] == req_id)["listing_preference"] == pref

        decided = client.post(
            f"/api/v1/resources/requests/{req_id}/decide",
            headers=_auth(owner_token),
            json={"action": "APPROVE"},
        ).get_json()["data"]["request"]
        assert decided["listing_preference"] == pref

        # Confirm removed listing still preserves listing_preference safely
        if pref == "GIVE_AWAY":
            rep_id = client.post(
                f"/api/v1/resources/{listing_id}/report",
                headers=_auth(requester_token),
                json={"reason": "Moderation check"},
            ).get_json()["data"]["report"]["id"]
            assert (
                client.post(
                    f"/api/v1/resources/admin/reports/{rep_id}/resolve",
                    headers=_auth(admin_token),
                    json={"status": "RESOLVED", "remove_listing": True},
                ).status_code
                == 200
            )
            after_remove = client.get(
                "/api/v1/resources/requests/mine", headers=_auth(requester_token)
            ).get_json()["data"]["requests"]
            removed_req = next(r for r in after_remove if r["id"] == req_id)
            assert removed_req["listing_status"] == "REMOVED"
            assert removed_req["listing_preference"] == "GIVE_AWAY"

            # Recipient can still confirm receipt on removed GIVE_AWAY listing
            done = client.post(
                f"/api/v1/resources/requests/{req_id}/complete",
                headers=_auth(requester_token),
            )
            assert done.status_code == 200
            assert done.get_json()["data"]["request"]["listing_preference"] == "GIVE_AWAY"
            assert done.get_json()["data"]["request"]["status"] == "COMPLETED"

    # Defensive check: detached request with no listing returns None safely
    with app.app_context():
        detached = ResourceRequest(
            id=999,
            listing_id=999,
            requester_id=1,
            message="Detached",
            status=ResourceRequestStatus.PENDING,
        )
        assert detached.to_dict()["listing_preference"] is None
