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
    assert item["image_url"] is not None
    img_dl = client.get(item["image_url"], headers=_auth(owner_token))
    assert img_dl.status_code == 200
    assert img_dl.headers.get("X-Content-Type-Options") == "nosniff"
    assert img_dl.headers.get("Cache-Control") == "no-store"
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


def test_delete_item_blocks_active_claims_and_contribution_history(app, client, seed_users):
    from app.data.reputation_seed import seed_reputation_defaults
    from app.extensions import db
    from app.models import AuditLog
    from app.models.lost_found import ClaimStatus, LostFoundClaim, LostFoundItem, LostFoundMessage
    from app.models.reputation import ContributionEvent, ContributionStatus

    with app.app_context():
        seed_reputation_defaults(commit=True)

    reporter_tok = _login(client, seed_users["student_email"], "Campus@1234")
    claimant_tok = _login(client, seed_users["lecturer_email"], "Campus@1234")
    admin_tok = _login(client, seed_users["admin_email"], "Campus@1234")

    def _create_item(name: str, token: str = reporter_tok) -> int:
        resp = client.post(
            "/api/v1/lost-found/",
            headers=_auth(token),
            json={
                "report_type": "FOUND",
                "item_name": name,
                "description": "Deletion guard test",
                "category": "OTHER",
                "incident_date": "2026-12-20",
                "location_hint": "Main Block",
            },
        )
        assert resp.status_code == 201
        return resp.get_json()["data"]["item"]["id"]

    # 1. Safe deletion works when no claims exist; non-reporter blocked (403); audit logged ONLY on success
    clean_id = _create_item("Clean Item")
    assert client.delete(f"/api/v1/lost-found/{clean_id}", headers=_auth(claimant_tok)).status_code == 403
    with app.app_context():
        assert AuditLog.query.filter_by(action="LOST_FOUND_ITEM_DELETED", entity_id=clean_id).count() == 0
    assert client.delete(f"/api/v1/lost-found/{clean_id}", headers=_auth(reporter_tok)).status_code == 200
    with app.app_context():
        assert db.session.get(LostFoundItem, clean_id) is None
        assert AuditLog.query.filter_by(action="LOST_FOUND_ITEM_DELETED", entity_id=clean_id).count() == 1

    # 2. PENDING and REJECTED claims block hard-delete (history preserved; failed deletes not audited)
    pend_id = _create_item("Pending Claim Item")
    pend_cid = client.post(
        f"/api/v1/lost-found/{pend_id}/claims",
        headers=_auth(claimant_tok),
        json={"verification_answer": "Blue cover"},
    ).get_json()["data"]["claim"]["id"]
    for tok in (reporter_tok, admin_tok):
        blocked = client.delete(f"/api/v1/lost-found/{pend_id}", headers=_auth(tok))
        assert blocked.status_code == 409
        assert blocked.get_json()["error"]["code"] == "ITEM_IN_USE"
    assert (
        client.post(
            f"/api/v1/lost-found/claims/{pend_cid}/decide",
            headers=_auth(reporter_tok),
            json={"action": "REJECT"},
        ).status_code
        == 200
    )
    blocked_rej = client.delete(f"/api/v1/lost-found/{pend_id}", headers=_auth(reporter_tok))
    assert blocked_rej.status_code == 409
    assert blocked_rej.get_json()["error"]["code"] == "ITEM_IN_USE"
    with app.app_context():
        assert db.session.get(LostFoundItem, pend_id) is not None
        assert db.session.get(LostFoundClaim, pend_cid) is not None
        # Total deletion audit count stays 1 (only clean_id; SQLite may reuse id=1)
        assert AuditLog.query.filter_by(action="LOST_FOUND_ITEM_DELETED").count() == 1

    # 3. CANCELLED claim blocks hard-delete
    canc_id = _create_item("Cancelled Claim Item")
    canc_cid = client.post(
        f"/api/v1/lost-found/{canc_id}/claims",
        headers=_auth(claimant_tok),
        json={"verification_answer": "Test"},
    ).get_json()["data"]["claim"]["id"]
    with app.app_context():
        db.session.get(LostFoundClaim, canc_cid).status = ClaimStatus.CANCELLED
        db.session.commit()
    assert client.delete(f"/api/v1/lost-found/{canc_id}", headers=_auth(reporter_tok)).status_code == 409

    # 4. DISPUTED claim blocks hard-delete; Admin REMOVE_ITEM soft-removal still works
    disp_id = _create_item("Disputed Item")
    disp_cid = client.post(
        f"/api/v1/lost-found/{disp_id}/claims",
        headers=_auth(claimant_tok),
        json={"verification_answer": "Maybe mine"},
    ).get_json()["data"]["claim"]["id"]
    assert (
        client.post(
            f"/api/v1/lost-found/claims/{disp_cid}/flag",
            headers=_auth(reporter_tok),
            json={"reason": "Suspicious claim"},
        ).status_code
        == 200
    )
    for tok in (reporter_tok, admin_tok):
        blocked = client.delete(f"/api/v1/lost-found/{disp_id}", headers=_auth(tok))
        assert blocked.status_code == 409
        assert blocked.get_json()["error"]["code"] == "ITEM_IN_USE"
    assert (
        client.post(
            f"/api/v1/lost-found/admin/disputes/{disp_cid}/resolve",
            headers=_auth(admin_tok),
            json={"action": "REMOVE_ITEM", "note": "Removed after review"},
        ).status_code
        == 200
    )
    with app.app_context():
        assert db.session.get(LostFoundItem, disp_id) is not None
        assert db.session.get(LostFoundClaim, disp_cid) is not None

    # 5. RESOLVED claim with 0 reputation points (faculty helper) blocks hard-delete
    fac_item_id = _create_item("Faculty Resolved Item", token=claimant_tok)
    fac_cid = client.post(
        f"/api/v1/lost-found/{fac_item_id}/claims",
        headers=_auth(reporter_tok),
        json={"verification_answer": "Matches"},
    ).get_json()["data"]["claim"]["id"]
    assert client.post(f"/api/v1/lost-found/claims/{fac_cid}/decide", headers=_auth(claimant_tok), json={"action": "VERIFY"}).status_code == 200
    assert client.post(f"/api/v1/lost-found/claims/{fac_cid}/resolve", headers=_auth(claimant_tok)).status_code == 200
    with app.app_context():
        assert ContributionEvent.query.filter_by(source_entity_type="lost_found_claim", source_entity_id=fac_cid).count() == 0
    assert client.delete(f"/api/v1/lost-found/{fac_item_id}", headers=_auth(claimant_tok)).status_code == 409

    # 6. VERIFIED claim + messages + REVOKED ContributionEvent block hard-delete with exact details
    res_id = _create_item("Resolved With Points")
    res_cid = client.post(
        f"/api/v1/lost-found/{res_id}/claims",
        headers=_auth(claimant_tok),
        json={"verification_answer": "Serial 12345"},
    ).get_json()["data"]["claim"]["id"]
    assert client.post(f"/api/v1/lost-found/claims/{res_cid}/decide", headers=_auth(reporter_tok), json={"action": "VERIFY"}).status_code == 200
    msg_id = client.post(
        f"/api/v1/lost-found/claims/{res_cid}/messages",
        headers=_auth(reporter_tok),
        json={"body": "Handover at desk"},
    ).get_json()["data"]["message"]["id"]
    blocked_msg = client.delete(f"/api/v1/lost-found/{res_id}", headers=_auth(reporter_tok))
    assert blocked_msg.status_code == 409
    assert blocked_msg.get_json()["error"]["details"]["messages"] == 1
    assert client.post(f"/api/v1/lost-found/claims/{res_cid}/resolve", headers=_auth(reporter_tok)).status_code == 200
    with app.app_context():
        evt = ContributionEvent.query.filter_by(
            source_entity_type="lost_found_claim", source_entity_id=res_cid
        ).first()
        assert evt is not None
        evt.status = ContributionStatus.REVOKED
        db.session.commit()
    blocked_rev = client.delete(f"/api/v1/lost-found/{res_id}", headers=_auth(admin_tok))
    assert blocked_rev.status_code == 409
    assert blocked_rev.get_json()["error"]["details"]["contribution_events"] == 1
    with app.app_context():
        assert db.session.get(LostFoundItem, res_id) is not None
        assert db.session.get(LostFoundClaim, res_cid) is not None
        assert db.session.get(LostFoundMessage, msg_id) is not None


def test_lost_found_delete_and_child_creation_use_row_locks(app, seed_users, monkeypatch):
    from sqlalchemy.orm import Query

    from app.extensions import db
    from app.models import User
    from app.services import lost_found_service

    locked_calls = []
    orig_wfu = Query.with_for_update

    def tracking_wfu(self, *args, **kwargs):
        if any(getattr(desc.get("entity"), "__tablename__", None) == "lost_found_items" for desc in self.column_descriptions):
            locked_calls.append(True)
        return orig_wfu(self, *args, **kwargs)

    monkeypatch.setattr(Query, "with_for_update", tracking_wfu)

    with app.app_context():
        reporter = User.query.filter_by(email=seed_users["student_email"]).first()
        claimant = User.query.filter_by(email=seed_users["lecturer_email"]).first()
        item = lost_found_service.create_item(
            reporter,
            {
                "report_type": "FOUND",
                "item_name": "Lock Test Keys",
                "description": "Verify row locking",
                "category": "KEYS",
                "incident_date": "2026-12-20",
                "location_hint": "Gate",
            },
        )
        item_id = item.id
        db.session.commit()

        locked_calls.clear()
        claim = lost_found_service.submit_claim(item_id, claimant, "Red keychain")
        assert len(locked_calls) == 1

        locked_calls.clear()
        lost_found_service.post_claim_message(claim.id, reporter, "Confirm pickup")
        assert len(locked_calls) == 1

        locked_calls.clear()
        try:
            lost_found_service.delete_item(item_id, reporter)
            assert False, "Expected ITEM_IN_USE"
        except Exception as exc:
            assert getattr(exc, "code", None) == "ITEM_IN_USE"
        assert len(locked_calls) == 1


def test_lost_found_image_authorization_for_active_removed_and_orphan_files(app, client, seed_users):
    import os

    from app.extensions import db
    from app.models import StudentProfile, SystemRole, User, UserProfile
    from app.utils.security import hash_password

    with app.app_context():
        other_student = User(
            email="other.lf.student@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(other_student)
        db.session.flush()
        db.session.add(UserProfile(user_id=other_student.id, full_name="Other Student"))
        db.session.add(
            StudentProfile(
                user_id=other_student.id,
                student_id="LF2026099",
                department_id=seed_users["department_id"],
                semester=4,
                admission_year=2024,
            )
        )
        db.session.commit()
        other_student_email = other_student.email

    reporter_tok = _login(client, seed_users["student_email"], "Campus@1234")
    other_student_tok = _login(client, other_student_email, "Campus@1234")
    claimant_tok = _login(client, seed_users["lecturer_email"], "Campus@1234")
    admin_tok = _login(client, seed_users["admin_email"], "Campus@1234")

    # Create an active report with an image
    create_resp = client.post(
        "/api/v1/lost-found/",
        headers=_auth(reporter_tok),
        data={
            "report_type": "FOUND",
            "item_name": "Blue Water Bottle",
            "description": "Steel bottle found near canteen",
            "category": "OTHER",
            "incident_date": "2026-12-20",
            "location_hint": "Canteen",
            "image": (BytesIO(VALID_PNG_BYTES), "bottle.png"),
        },
        content_type="multipart/form-data",
    )
    assert create_resp.status_code == 201
    item = create_resp.get_json()["data"]["item"]
    item_id = item["id"]
    image_url = item["image_url"]
    assert image_url is not None

    # Active item image is accessible to authenticated users with security headers
    active_resp = client.get(image_url, headers=_auth(other_student_tok))
    assert active_resp.status_code == 200
    assert active_resp.headers.get("Cache-Control") == "no-store"
    assert active_resp.headers.get("X-Content-Type-Options") == "nosniff"

    # Soft-remove the item through the supported dispute moderation workflow
    claim_id = client.post(
        f"/api/v1/lost-found/{item_id}/claims",
        headers=_auth(claimant_tok),
        json={"verification_answer": "Sticker on bottom"},
    ).get_json()["data"]["claim"]["id"]
    assert (
        client.post(
            f"/api/v1/lost-found/claims/{claim_id}/flag",
            headers=_auth(reporter_tok),
            json={"reason": "Suspicious claim for moderation"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/lost-found/admin/disputes/{claim_id}/resolve",
            headers=_auth(admin_tok),
            json={"action": "REMOVE_ITEM", "note": "Removed after review"},
        ).status_code
        == 200
    )

    # Reporter and Administrator can still retrieve the removed item's image with headers
    for allowed_tok in (reporter_tok, admin_tok):
        resp = client.get(image_url, headers=_auth(allowed_tok))
        assert resp.status_code == 200
        assert resp.headers.get("Cache-Control") == "no-store"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"

    # Another authenticated student receives 404 for the removed item's image
    blocked_resp = client.get(image_url, headers=_auth(other_student_tok))
    assert blocked_resp.status_code == 404

    # Orphan image file on disk with no owning DB record returns 404
    upload_dir = os.path.join(app.config["UPLOAD_FOLDER"], "lost_found")
    os.makedirs(upload_dir, exist_ok=True)
    orphan_path = os.path.join(upload_dir, "orphan_no_owner.png")
    with open(orphan_path, "wb") as fh:
        fh.write(VALID_PNG_BYTES)

    orphan_resp = client.get(
        "/api/v1/lost-found/images/orphan_no_owner.png",
        headers=_auth(other_student_tok),
    )
    assert orphan_resp.status_code == 404
