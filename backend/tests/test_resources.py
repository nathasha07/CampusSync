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
    assert img_resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert img_resp.headers.get("Cache-Control") == "no-store"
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


def test_delete_listing_blocks_active_workflows_and_contribution_history(app, client, seed_users):
    from app.data.reputation_seed import seed_reputation_defaults
    from app.extensions import db
    from app.models import AuditLog, Department, StudentProfile, SystemRole, User, UserProfile
    from app.models.reputation import ContributionEvent, ContributionStatus
    from app.models.resource import ResourceListing, ResourceReport, ResourceRequest, ResourceStatus
    from app.utils.security import hash_password

    with app.app_context():
        seed_reputation_defaults(commit=True)

    owner_tok = _login(client, seed_users["student_email"], "Campus@1234")
    fac_tok = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_tok = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_tok = _login(client, seed_users["admin_email"], "Campus@1234")

    # Create a second active student so LEND return awards reputation points
    with app.app_context():
        dept = db.session.get(Department, seed_users["department_id"])
        stu2 = User(
            email="res.del.stu2@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(stu2)
        db.session.flush()
        db.session.add(UserProfile(user_id=stu2.id, full_name="Second Student"))
        db.session.add(
            StudentProfile(
                user_id=stu2.id,
                student_id="CS2024999",
                department_id=dept.id,
                semester=4,
                admission_year=2024,
            )
        )
        db.session.commit()

    stu2_tok = _login(client, "res.del.stu2@campus.edu", "Campus@1234")

    def _create_listing(title: str, pref: str = "LEND", token: str = owner_tok) -> int:
        resp = client.post(
            "/api/v1/resources/",
            headers=_auth(token),
            json={
                "title": title,
                "description": "Deletion guard test",
                "category": "BOOKS",
                "condition": "GOOD",
                "preference": pref,
            },
        )
        assert resp.status_code == 201
        return resp.get_json()["data"]["listing"]["id"]

    # 1. Safe deletion works when no dependents exist; non-owner blocked (403); audit logged only on success
    clean_id = _create_listing("Clean Listing")
    assert client.delete(f"/api/v1/resources/{clean_id}", headers=_auth(fac_tok)).status_code == 403
    with app.app_context():
        assert AuditLog.query.filter_by(action="RESOURCE_LISTING_DELETED", entity_id=clean_id).count() == 0
    assert client.delete(f"/api/v1/resources/{clean_id}", headers=_auth(owner_tok)).status_code == 200
    with app.app_context():
        assert db.session.get(ResourceListing, clean_id) is None
        assert AuditLog.query.filter_by(action="RESOURCE_LISTING_DELETED", entity_id=clean_id).count() == 1

    # 2. PENDING and even CANCELLED requests block hard-delete (history preserved)
    pend_id = _create_listing("Pending Req Listing")
    pend_req_id = client.post(
        f"/api/v1/resources/{pend_id}/requests",
        headers=_auth(fac_tok),
        json={"message": "Want to borrow"},
    ).get_json()["data"]["request"]["id"]
    for tok in (owner_tok, admin_tok):
        blocked = client.delete(f"/api/v1/resources/{pend_id}", headers=_auth(tok))
        assert blocked.status_code == 409
        assert blocked.get_json()["error"]["code"] == "LISTING_IN_USE"
    assert client.post(f"/api/v1/resources/requests/{pend_req_id}/cancel", headers=_auth(fac_tok)).status_code == 200
    blocked_cancelled = client.delete(f"/api/v1/resources/{pend_id}", headers=_auth(owner_tok))
    assert blocked_cancelled.status_code == 409
    assert blocked_cancelled.get_json()["error"]["code"] == "LISTING_IN_USE"
    with app.app_context():
        assert db.session.get(ResourceListing, pend_id) is not None
        assert db.session.get(ResourceRequest, pend_req_id) is not None
        # Total deletion audit count stays 1 (only clean_id; SQLite may reuse id=1)
        assert AuditLog.query.filter_by(action="RESOURCE_LISTING_DELETED").count() == 1

    # 3. Completed/RETURNED faculty-to-faculty request (0 reputation points) blocks hard-delete
    fac_listing_id = _create_listing("Faculty Returned Listing", token=fac_tok)
    fac_req_id = client.post(
        f"/api/v1/resources/{fac_listing_id}/requests",
        headers=_auth(hod_tok),
        json={"message": "Borrowing briefly"},
    ).get_json()["data"]["request"]["id"]
    assert client.post(f"/api/v1/resources/requests/{fac_req_id}/decide", headers=_auth(fac_tok), json={"action": "APPROVE"}).status_code == 200
    assert client.post(f"/api/v1/resources/requests/{fac_req_id}/return", headers=_auth(fac_tok)).status_code == 200
    with app.app_context():
        assert ContributionEvent.query.filter_by(source_entity_type="resource_request", source_entity_id=fac_req_id).count() == 0
    blocked_ret = client.delete(f"/api/v1/resources/{fac_listing_id}", headers=_auth(fac_tok))
    assert blocked_ret.status_code == 409
    assert blocked_ret.get_json()["error"]["code"] == "LISTING_IN_USE"

    # 4. OPEN, RESOLVED, and DISMISSED reports all block hard-delete
    rep_open_id = _create_listing("Open Report Listing")
    rep_id = client.post(
        f"/api/v1/resources/{rep_open_id}/report",
        headers=_auth(fac_tok),
        json={"reason": "Needs review"},
    ).get_json()["data"]["report"]["id"]
    assert client.delete(f"/api/v1/resources/{rep_open_id}", headers=_auth(admin_tok)).status_code == 409
    assert client.post(
        f"/api/v1/resources/admin/reports/{rep_id}/resolve",
        headers=_auth(admin_tok),
        json={"status": "DISMISSED", "resolution_note": "Fine"},
    ).status_code == 200
    blocked_rep = client.delete(f"/api/v1/resources/{rep_open_id}", headers=_auth(owner_tok))
    assert blocked_rep.status_code == 409
    assert blocked_rep.get_json()["error"]["code"] == "LISTING_IN_USE"
    with app.app_context():
        assert db.session.get(ResourceReport, rep_id) is not None

    # 5. Resolved report also blocks hard-delete
    rep_res_id = _create_listing("Resolved Report Listing")
    rep2_id = client.post(
        f"/api/v1/resources/{rep_res_id}/report",
        headers=_auth(fac_tok),
        json={"reason": "Check policy"},
    ).get_json()["data"]["report"]["id"]
    assert client.post(
        f"/api/v1/resources/admin/reports/{rep2_id}/resolve",
        headers=_auth(admin_tok),
        json={"status": "RESOLVED", "resolution_note": "Warning sent"},
    ).status_code == 200
    assert client.delete(f"/api/v1/resources/{rep_res_id}", headers=_auth(admin_tok)).status_code == 409

    # 6. LENT_OUT without request rows still blocks hard-delete
    lent_only_id = _create_listing("Lent Only Listing")
    with app.app_context():
        db.session.get(ResourceListing, lent_only_id).status = ResourceStatus.LENT_OUT
        db.session.commit()
    assert client.delete(f"/api/v1/resources/{lent_only_id}", headers=_auth(owner_tok)).status_code == 409

    # 7. Active APPROVED loan, AWARDED, AND REVOKED ContributionEvents block hard-delete; soft-removal still works
    loan_id = _create_listing("Active Loan Listing")
    loan_req_id = client.post(
        f"/api/v1/resources/{loan_id}/requests",
        headers=_auth(stu2_tok),
        json={"message": "Borrow for exam"},
    ).get_json()["data"]["request"]["id"]
    assert (
        client.post(
            f"/api/v1/resources/requests/{loan_req_id}/decide",
            headers=_auth(owner_tok),
            json={"action": "APPROVE"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/resources/{loan_id}", headers=_auth(owner_tok)).status_code == 409
    assert client.post(f"/api/v1/resources/requests/{loan_req_id}/return", headers=_auth(owner_tok)).status_code == 200
    with app.app_context():
        evts = ContributionEvent.query.filter_by(
            source_entity_type="resource_request", source_entity_id=loan_req_id
        ).all()
        assert len(evts) == 2
        for e in evts:
            e.status = ContributionStatus.REVOKED
        db.session.commit()
    blocked_revoked = client.delete(f"/api/v1/resources/{loan_id}", headers=_auth(admin_tok))
    assert blocked_revoked.status_code == 409
    assert blocked_revoked.get_json()["error"]["code"] == "LISTING_IN_USE"
    assert blocked_revoked.get_json()["error"]["details"]["contribution_events"] == 2
    assert (
        client.post(
            f"/api/v1/resources/admin/{loan_id}/moderate",
            headers=_auth(admin_tok),
            json={"status": "REMOVED", "moderation_note": "Archived"},
        ).status_code
        == 200
    )
    with app.app_context():
        assert db.session.get(ResourceListing, loan_id) is not None
        assert db.session.get(ResourceRequest, loan_req_id) is not None
        assert (
            ContributionEvent.query.filter_by(
                source_entity_type="resource_request", source_entity_id=loan_req_id
            ).count()
            == 2
        )


def test_resource_delete_and_child_creation_use_row_locks(app, seed_users, monkeypatch):
    from sqlalchemy.orm import Query

    from app.extensions import db
    from app.models import User
    from app.models.resource import ResourceListing
    from app.services import resource_service

    locked_calls = []
    orig_wfu = Query.with_for_update

    def tracking_wfu(self, *args, **kwargs):
        if any(getattr(desc.get("entity"), "__tablename__", None) == "resource_listings" for desc in self.column_descriptions):
            locked_calls.append(True)
        return orig_wfu(self, *args, **kwargs)

    monkeypatch.setattr(Query, "with_for_update", tracking_wfu)

    with app.app_context():
        owner = User.query.filter_by(email=seed_users["student_email"]).first()
        other = User.query.filter_by(email=seed_users["lecturer_email"]).first()
        listing = resource_service.create_listing(
            owner,
            {
                "title": "Lock Test Book",
                "description": "Verify row locking",
                "category": "BOOKS",
                "condition": "GOOD",
                "preference": "LEND",
            },
        )
        listing_id = listing.id
        db.session.commit()

        locked_calls.clear()
        resource_service.create_resource_request(listing_id, other, "Need it")
        assert len(locked_calls) == 1

        locked_calls.clear()
        resource_service.report_listing(listing_id, other, "Check")
        assert len(locked_calls) == 1

        locked_calls.clear()
        try:
            resource_service.delete_listing(listing_id, owner)
            assert False, "Expected LISTING_IN_USE"
        except Exception as exc:
            assert getattr(exc, "code", None) == "LISTING_IN_USE"
        assert len(locked_calls) == 1


def test_update_listing_preference_lock_status_guards_and_commit_safe_image(
    app, client, seed_users, monkeypatch
):
    import os

    from app.extensions import db
    from app.models.resource import ResourceListing, ResourceRequest, ResourceRequestStatus
    from app.services import resource_service

    owner_tok = _login(client, seed_users["student_email"], "Campus@1234")
    other_tok = _login(client, seed_users["lecturer_email"], "Campus@1234")
    admin_tok = _login(client, seed_users["admin_email"], "Campus@1234")

    def _create_listing(title: str, pref: str = "LEND") -> int:
        resp = client.post(
            "/api/v1/resources/",
            headers=_auth(owner_tok),
            json={
                "title": title,
                "description": "Lifecycle guard test",
                "category": "BOOKS",
                "condition": "GOOD",
                "preference": pref,
            },
        )
        assert resp.status_code == 201
        return resp.get_json()["data"]["listing"]["id"]

    # 1. Legitimate metadata edit, AVAILABLE <-> UNAVAILABLE toggle, and idempotent updates succeed
    clean_id = _create_listing("Editable Listing", "LEND")
    assert (
        client.patch(
            f"/api/v1/resources/{clean_id}",
            headers=_auth(owner_tok),
            json={
                "title": "Edited Title",
                "pickup_location": "Library",
                "preference": "EXCHANGE",
                "status": "UNAVAILABLE",
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/resources/{clean_id}",
            headers=_auth(owner_tok),
            json={"status": "UNAVAILABLE", "preference": "EXCHANGE"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/resources/{clean_id}",
            headers=_auth(owner_tok),
            json={"status": "AVAILABLE"},
        ).status_code
        == 200
    )
    # Manual LENT_OUT rejected (400 INVALID_STATE)
    manual_lent = client.patch(
        f"/api/v1/resources/{clean_id}",
        headers=_auth(owner_tok),
        json={"status": "LENT_OUT"},
    )
    assert manual_lent.status_code == 400
    assert manual_lent.get_json()["error"]["code"] == "INVALID_STATE"
    # Direct REMOVED via PATCH remains 403
    assert (
        client.patch(
            f"/api/v1/resources/{clean_id}",
            headers=_auth(owner_tok),
            json={"status": "REMOVED"},
        ).status_code
        == 403
    )

    # 2. Preference change blocked (409 PREFERENCE_LOCKED) across ALL 6 request statuses; unchanged allowed
    for target_status in (
        ResourceRequestStatus.PENDING,
        ResourceRequestStatus.APPROVED,
        ResourceRequestStatus.CANCELLED,
        ResourceRequestStatus.REJECTED,
        ResourceRequestStatus.RETURNED,
        ResourceRequestStatus.COMPLETED,
    ):
        lid = _create_listing(f"Pref Lock {target_status.value}", "LEND")
        req_id = client.post(
            f"/api/v1/resources/{lid}/requests",
            headers=_auth(other_tok),
            json={"message": "Testing lock"},
        ).get_json()["data"]["request"]["id"]
        with app.app_context():
            db.session.get(ResourceRequest, req_id).status = target_status
            db.session.commit()

        blocked = client.patch(
            f"/api/v1/resources/{lid}",
            headers=_auth(owner_tok),
            json={"preference": "GIVE_AWAY"},
        )
        assert blocked.status_code == 409, f"Expected 409 for {target_status.value}"
        assert blocked.get_json()["error"]["code"] == "PREFERENCE_LOCKED"

        # Passing unchanged preference still succeeds
        same_ok = client.patch(
            f"/api/v1/resources/{lid}",
            headers=_auth(owner_tok),
            json={"preference": "LEND", "title": f"Updated {target_status.value}"},
        )
        assert same_ok.status_code == 200

    # 3. Status changes blocked (409 LISTING_IN_USE) during APPROVED LEND, EXCHANGE, and GIVE_AWAY
    for pref in ("LEND", "EXCHANGE", "GIVE_AWAY"):
        lid = _create_listing(f"Active {pref}", pref)
        rid = client.post(
            f"/api/v1/resources/{lid}/requests",
            headers=_auth(other_tok),
            json={"message": f"Request {pref}"},
        ).get_json()["data"]["request"]["id"]
        assert (
            client.post(
                f"/api/v1/resources/requests/{rid}/decide",
                headers=_auth(owner_tok),
                json={"action": "APPROVE"},
            ).status_code
            == 200
        )
        target_status = "AVAILABLE" if pref == "LEND" else "AVAILABLE"
        blocked_av = client.patch(
            f"/api/v1/resources/{lid}",
            headers=_auth(owner_tok),
            json={"status": target_status},
        )
        assert blocked_av.status_code == 409
        assert blocked_av.get_json()["error"]["code"] == "LISTING_IN_USE"

        if pref == "LEND":
            blocked_unav = client.patch(
                f"/api/v1/resources/{lid}",
                headers=_auth(owner_tok),
                json={"status": "UNAVAILABLE"},
            )
            assert blocked_unav.status_code == 409
            assert blocked_unav.get_json()["error"]["code"] == "LISTING_IN_USE"
            assert (
                client.post(
                    f"/api/v1/resources/requests/{rid}/return",
                    headers=_auth(owner_tok),
                ).status_code
                == 200
            )
        elif pref == "EXCHANGE":
            assert (
                client.post(
                    f"/api/v1/resources/requests/{rid}/complete",
                    headers=_auth(owner_tok),
                ).status_code
                == 200
            )
            assert (
                client.post(
                    f"/api/v1/resources/requests/{rid}/complete",
                    headers=_auth(other_tok),
                ).status_code
                == 200
            )
        else:
            assert (
                client.post(
                    f"/api/v1/resources/requests/{rid}/complete",
                    headers=_auth(other_tok),
                ).status_code
                == 200
            )

        # Completed EXCHANGE & GIVE_AWAY cannot be re-listed as AVAILABLE (409 LISTING_COMPLETED)
        if pref in ("EXCHANGE", "GIVE_AWAY"):
            relist = client.patch(
                f"/api/v1/resources/{lid}",
                headers=_auth(owner_tok),
                json={"status": "AVAILABLE"},
            )
            assert relist.status_code == 409
            assert relist.get_json()["error"]["code"] == "LISTING_COMPLETED"

    # 4. Admin REMOVED moderation still works and blocks subsequent owner edit (403 LISTING_REMOVED)
    assert (
        client.post(
            f"/api/v1/resources/admin/{clean_id}/moderate",
            headers=_auth(admin_tok),
            json={"status": "REMOVED", "moderation_note": "Policy"},
        ).status_code
        == 200
    )
    removed_edit = client.patch(
        f"/api/v1/resources/{clean_id}",
        headers=_auth(owner_tok),
        json={"title": "Should Fail"},
    )
    assert removed_edit.status_code == 403
    assert removed_edit.get_json()["error"]["code"] == "LISTING_REMOVED"

    # 5. Old image remains intact (and new image removed) if commit fails during update_listing()
    img_resp = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        data={
            "title": "Image Rollback Listing",
            "description": "Has image",
            "category": "BOOKS",
            "condition": "GOOD",
            "preference": "LEND",
            "image": (BytesIO(VALID_PNG_BYTES), "orig.png"),
        },
        content_type="multipart/form-data",
    )
    assert img_resp.status_code == 201
    img_listing_id = img_resp.get_json()["data"]["listing"]["id"]
    with app.app_context():
        orig_name = db.session.get(ResourceListing, img_listing_id).image_filename
        res_dir = os.path.join(app.config["UPLOAD_FOLDER"], "resources")
        before_files = set(os.listdir(res_dir))
        assert orig_name in before_files

        orig_commit = db.session.commit

        def fail_commit():
            raise RuntimeError("Simulated commit failure")

        monkeypatch.setattr(db.session, "commit", fail_commit)
        from werkzeug.datastructures import FileStorage
        from app.models import User

        owner_user = User.query.filter_by(email=seed_users["student_email"]).first()
        new_upload = FileStorage(
            stream=BytesIO(VALID_PNG_BYTES),
            filename="replacement.png",
            content_type="image/png",
        )
        try:
            resource_service.update_listing(
                img_listing_id, owner_user, {"title": "New Title"}, image_file=new_upload
            )
            assert False, "Expected RuntimeError"
        except RuntimeError:
            pass
        finally:
            monkeypatch.setattr(db.session, "commit", orig_commit)

        after_files = set(os.listdir(res_dir))
        assert orig_name in after_files
        assert after_files == before_files
        assert db.session.get(ResourceListing, img_listing_id).image_filename == orig_name


def test_update_and_decide_use_consistent_row_locks(app, seed_users, monkeypatch):
    from sqlalchemy.orm import Query

    from app.extensions import db
    from app.models import User
    from app.services import resource_service

    lock_order: list[str] = []
    orig_wfu = Query.with_for_update

    def tracking_wfu(self, *args, **kwargs):
        for desc in self.column_descriptions:
            tbl = getattr(desc.get("entity"), "__tablename__", None)
            if tbl in ("resource_listings", "resource_requests"):
                lock_order.append(tbl)
        return orig_wfu(self, *args, **kwargs)

    monkeypatch.setattr(Query, "with_for_update", tracking_wfu)

    with app.app_context():
        owner = User.query.filter_by(email=seed_users["student_email"]).first()
        other = User.query.filter_by(email=seed_users["lecturer_email"]).first()
        listing = resource_service.create_listing(
            owner,
            {
                "title": "Lock Order Item",
                "description": "Test",
                "category": "BOOKS",
                "condition": "GOOD",
                "preference": "LEND",
            },
        )
        lid = listing.id
        db.session.commit()

        lock_order.clear()
        resource_service.update_listing(lid, owner, {"title": "Renamed"})
        assert lock_order == ["resource_listings"]

        req = resource_service.create_resource_request(lid, other, "Borrowing")
        lock_order.clear()
        resource_service.decide_resource_request(req.id, owner, "APPROVE")
        # Matches mark_request_returned / confirm_request_completion: req -> listing
        assert lock_order == ["resource_requests", "resource_listings"]


def test_resource_image_authorization_for_active_removed_and_orphan_files(app, client, seed_users):
    import os

    from app.extensions import db
    from app.models import StudentProfile, SystemRole, User, UserProfile
    from app.utils.security import hash_password

    with app.app_context():
        other_student = User(
            email="other.res.student@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(other_student)
        db.session.flush()
        db.session.add(UserProfile(user_id=other_student.id, full_name="Other Resource Student"))
        db.session.add(
            StudentProfile(
                user_id=other_student.id,
                student_id="RE2026099",
                department_id=seed_users["department_id"],
                semester=4,
                admission_year=2024,
            )
        )
        db.session.commit()
        other_student_email = other_student.email

    owner_tok = _login(client, seed_users["student_email"], "Campus@1234")
    other_student_tok = _login(client, other_student_email, "Campus@1234")
    admin_tok = _login(client, seed_users["admin_email"], "Campus@1234")

    # Create an active listing with an image
    create_resp = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        data={
            "title": "Signals Textbook",
            "description": "Clean copy with notes",
            "category": "BOOKS",
            "condition": "GOOD",
            "preference": "LEND",
            "image": (BytesIO(VALID_PNG_BYTES), "signals.png"),
        },
        content_type="multipart/form-data",
    )
    assert create_resp.status_code == 201
    listing = create_resp.get_json()["data"]["listing"]
    listing_id = listing["id"]
    image_url = listing["image_url"]
    assert image_url is not None

    # Active listing image is accessible to authenticated users with security headers
    active_resp = client.get(image_url, headers=_auth(other_student_tok))
    assert active_resp.status_code == 200
    assert active_resp.headers.get("Cache-Control") == "no-store"
    assert active_resp.headers.get("X-Content-Type-Options") == "nosniff"

    # Soft-remove the listing through the supported Admin moderation endpoint
    mod_resp = client.post(
        f"/api/v1/resources/admin/{listing_id}/moderate",
        headers=_auth(admin_tok),
        json={"status": "REMOVED", "moderation_note": "Removed after review"},
    )
    assert mod_resp.status_code == 200

    # Owner and Administrator can still retrieve the removed listing's image with headers
    for allowed_tok in (owner_tok, admin_tok):
        resp = client.get(image_url, headers=_auth(allowed_tok))
        assert resp.status_code == 200
        assert resp.headers.get("Cache-Control") == "no-store"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"

    # Another authenticated student receives 404 for the removed listing's image
    blocked_resp = client.get(image_url, headers=_auth(other_student_tok))
    assert blocked_resp.status_code == 404

    # Orphan image file on disk with no owning DB record returns 404
    upload_dir = os.path.join(app.config["UPLOAD_FOLDER"], "resources")
    os.makedirs(upload_dir, exist_ok=True)
    orphan_path = os.path.join(upload_dir, "orphan_resource_no_owner.png")
    with open(orphan_path, "wb") as fh:
        fh.write(VALID_PNG_BYTES)

    orphan_resp = client.get(
        "/api/v1/resources/images/orphan_resource_no_owner.png",
        headers=_auth(other_student_tok),
    )
    assert orphan_resp.status_code == 404
