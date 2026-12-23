"""Phase 15 Step 2 backend analytics RBAC, validation, aggregation, privacy, and dashboard fix tests."""

from datetime import date, datetime, time, timezone
import json

from app.data.reputation_seed import seed_reputation_defaults
from app.extensions import db
from app.models import (
    AcademicResource,
    AcademicResourceReport,
    AcademicResourceStatus,
    AcademicResourceType,
    Bulletin,
    BulletinRead,
    BulletinStatus,
    BulletinType,
    CampusService,
    Complaint,
    ComplaintCategory,
    ComplaintHistory,
    ComplaintStatus,
    ContributionEvent,
    ContributionStatus,
    Department,
    ExchangePreference,
    LostFoundCategory,
    LostFoundClaim,
    LostFoundItem,
    LostFoundItemStatus,
    LostFoundType,
    NoticeDetail,
    NoticePriority,
    Notification,
    ReportStatus,
    ResourceCategory,
    ResourceCondition,
    ResourceListing,
    ResourceReport,
    ResourceRequest,
    ResourceRequestStatus,
    ResourceStatus,
    Ride,
    RideRequest,
    RideRequestStatus,
    RideStatus,
    ServiceCategory,
    ServiceRequest,
    ServiceRequestItem,
    ServiceRequestStatus,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
    ClaimStatus,
)
from app.utils.security import hash_password

ANALYTICS_ENDPOINTS = (
    "/api/v1/analytics/overview",
    "/api/v1/analytics/departments",
    "/api/v1/analytics/complaints",
    "/api/v1/analytics/services",
    "/api/v1/analytics/modules",
)

FORBIDDEN_KEYS = {
    "email",
    "phone",
    "student_id",
    "faculty_id",
    "password_hash",
    "ip_address",
    "details_json",
    "description",
    "verification_answer",
    "leaderboard",
    "rank",
    "ranking",
    "rankings",
    "top_students",
    "top_contributors",
}


def _login(client, identifier: str, password: str = "Campus@1234") -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _assert_no_forbidden_keys(obj: object) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            assert k.lower() not in FORBIDDEN_KEYS, f"Unexpected forbidden key: {k}"
            _assert_no_forbidden_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_forbidden_keys(item)


def test_analytics_rbac_401_403_and_date_validation(client, seed_users):
    # Unauthenticated -> 401
    for path in ANALYTICS_ENDPOINTS:
        assert client.get(path).status_code == 401

    student_tok = _login(client, seed_users["student_email"])
    lecturer_tok = _login(client, seed_users["lecturer_email"])
    hod_tok = _login(client, seed_users["hod_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    # Non-admin roles -> 403
    for tok in (student_tok, lecturer_tok, hod_tok):
        for path in ANALYTICS_ENDPOINTS:
            assert client.get(path, headers=_auth(tok)).status_code == 403

    # Admin -> 200 on empty database with clean zero states
    for path in ANALYTICS_ENDPOINTS:
        resp = client.get(path, headers=_auth(admin_tok))
        assert resp.status_code == 200
        assert resp.get_json()["success"] is True

    ov = client.get("/api/v1/analytics/overview", headers=_auth(admin_tok)).get_json()["data"]
    assert ov["activity_trends"] == []
    assert ov["notifications"]["read_rate_pct"] == 0.0
    assert ov["academic_resources"]["downloads_scope"] == "ALL_TIME"

    comp = client.get("/api/v1/analytics/complaints", headers=_auth(admin_tok)).get_json()["data"]
    assert comp["total"] == 0
    assert comp["avg_resolution_hours"] is None
    assert comp["resolution_sample_count"] == 0
    assert comp["resolution_rate_pct"] == 0.0

    svc = client.get("/api/v1/analytics/services", headers=_auth(admin_tok)).get_json()["data"]
    assert svc["total"] == 0
    assert svc["avg_decision_hours"] is None
    assert svc["rates"] == {
        "approval_rate_pct": 0.0,
        "rejection_rate_pct": 0.0,
        "cancellation_rate_pct": 0.0,
    }

    # Invalid date formats & reversed range -> 422
    for bad_qs in (
        "?date_from=2026-13-01",
        "?date_to=2026-02-30",
        "?date_from=20261201",
        "?date_from=2026-1-5",
        "?date_from=not-a-date",
        "?date_from=2026-12-20&date_to=2026-12-10",
    ):
        for path in ANALYTICS_ENDPOINTS:
            resp = client.get(f"{path}{bad_qs}", headers=_auth(admin_tok))
            assert resp.status_code == 422, f"{path}{bad_qs} returned {resp.status_code}"


def test_analytics_department_active_filter_and_dashboard_fix(app, client, seed_users):
    with app.app_context():
        dept_id = seed_users["department_id"]

        # Create an inactive student inside the ACTIVE CSE department
        inactive_stu = User(
            email="inactive.student@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=False,
            must_change_password=False,
        )
        db.session.add(inactive_stu)
        db.session.flush()
        db.session.add(UserProfile(user_id=inactive_stu.id, full_name="Inactive Student"))
        db.session.add(
            StudentProfile(
                user_id=inactive_stu.id,
                student_id="INACTIVE-001",
                department_id=dept_id,
                semester=4,
                admission_year=2024,
            )
        )

        # Create an inactive department
        old_dept = Department(code="OLD", name="Inactive Old Dept", is_active=False)
        db.session.add(old_dept)
        db.session.commit()

    admin_tok = _login(client, seed_users["admin_email"])

    # Dashboard summary department_stats MUST exclude the inactive student (2 active seeded, 1 inactive added)
    dash = client.get("/api/v1/dashboard/summary", headers=_auth(admin_tok)).get_json()["data"]["summary"]
    assert dash["counts"]["total_students"] == 2
    assert dash["counts"]["total_faculty"] == 2
    cse_dash = next(d for d in dash["department_stats"] if d["code"] == "CSE")
    assert cse_dash["student_count"] == 2
    assert cse_dash["faculty_count"] == 2

    # Analytics departments endpoint excludes inactive dept & inactive student by default
    dept_resp = client.get("/api/v1/analytics/departments", headers=_auth(admin_tok))
    assert dept_resp.status_code == 200
    d_data = dept_resp.get_json()["data"]
    assert d_data["totals"]["departments"] == 1
    assert d_data["totals"]["active_students"] == 2
    assert d_data["totals"]["active_faculty"] == 2
    assert d_data["totals"]["active_hods"] == 1
    assert d_data["departments"][0]["has_active_hod"] is True

    # include_inactive=true reveals the inactive department without inflating active users
    incl = client.get(
        "/api/v1/analytics/departments?include_inactive=true", headers=_auth(admin_tok)
    ).get_json()["data"]
    assert incl["totals"]["departments"] == 2
    assert incl["totals"]["active_students"] == 2
    assert any(d["code"] == "OLD" and d["is_active"] is False for d in incl["departments"])


def test_analytics_exact_aggregations_date_bounds_and_privacy(app, client, seed_users):
    in_range_dt = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)
    end_of_day_dt = datetime(2026, 12, 10, 23, 59, 59, tzinfo=timezone.utc)
    next_midnight_dt = datetime(2026, 12, 11, 0, 0, 0, tzinfo=timezone.utc)

    with app.app_context():
        seed_reputation_defaults(commit=True)
        dept_id = seed_users["department_id"]
        stu = User.query.filter_by(email=seed_users["student_email"]).first()
        hod = User.query.filter_by(email=seed_users["hod_email"]).first()
        admin = User.query.filter_by(email=seed_users["admin_email"]).first()

        # Complaints: 1 resolved (4h) at 2026-12-10 12:00, 1 reopened unassigned at 23:59:59,
        # 1 excluded at 2026-12-11 00:00:00 (half-open boundary!)
        c1 = Complaint(
            reporter_id=stu.id,
            title="Fan broken",
            description="PRIVATE_COMPLAINT_TEXT_SECRET",
            category=ComplaintCategory.ELECTRICAL,
            status=ComplaintStatus.RESOLVED,
            assigned_department_id=dept_id,
            created_at=in_range_dt,
            updated_at=in_range_dt,
            resolved_at=datetime(2026, 12, 10, 16, 0, 0, tzinfo=timezone.utc),
        )
        c2 = Complaint(
            reporter_id=stu.id,
            title="Wifi down",
            description="PRIVATE_WIFI_NOTE",
            category=ComplaintCategory.INTERNET_IT,
            status=ComplaintStatus.REOPENED,
            assigned_department_id=None,
            created_at=end_of_day_dt,
            updated_at=end_of_day_dt,
        )
        c_out = Complaint(
            reporter_id=stu.id,
            title="Outside window",
            description="SHOULD_BE_EXCLUDED",
            category=ComplaintCategory.SAFETY,
            status=ComplaintStatus.SUBMITTED,
            assigned_department_id=dept_id,
            created_at=next_midnight_dt,
            updated_at=next_midnight_dt,
        )
        db.session.add_all([c1, c2, c_out])
        db.session.flush()
        db.session.add(
            ComplaintHistory(
                complaint_id=c2.id,
                actor_user_id=admin.id,
                from_status="RESOLVED",
                to_status="REOPENED",
                created_at=end_of_day_dt,
            )
        )

        # Campus Services: 1 approved (2h), 1 rejected (6h), 1 cancelled, 1 pending
        svc1 = CampusService(name="Seminar Hall", category=ServiceCategory.VENUE, is_active=True)
        svc2 = CampusService(name="Projector", category=ServiceCategory.EQUIPMENT, is_active=True)
        svc3 = CampusService(name="Legacy Room", category=ServiceCategory.FACILITY, is_active=False)
        db.session.add_all([svc1, svc2, svc3])
        db.session.flush()

        def _make_sr(idx: int, status: ServiceRequestStatus, decided_at=None, created=in_range_dt):
            return ServiceRequest(
                requester_id=stu.id,
                department_id=dept_id,
                assigned_hod_user_id=hod.id,
                title=f"Event {idx}",
                organizing_team="CSE Club",
                purpose="Workshop",
                event_description="Desc",
                event_date=date(2026, 12, 20),
                start_time=time(9, 0),
                end_time=time(11, 0),
                letter_filename=f"letter_{idx}.pdf",
                status=status,
                decided_at=decided_at,
                created_at=created,
                updated_at=created,
            )

        sr1 = _make_sr(1, ServiceRequestStatus.APPROVED, datetime(2026, 12, 10, 14, 0, 0, tzinfo=timezone.utc))
        sr2 = _make_sr(2, ServiceRequestStatus.REJECTED, datetime(2026, 12, 10, 18, 0, 0, tzinfo=timezone.utc))
        sr3 = _make_sr(3, ServiceRequestStatus.CANCELLED)
        sr4 = _make_sr(4, ServiceRequestStatus.PENDING)
        db.session.add_all([sr1, sr2, sr3, sr4])
        db.session.flush()
        db.session.add_all(
            [
                ServiceRequestItem(service_request_id=sr1.id, service_id=svc1.id),
                ServiceRequestItem(service_request_id=sr2.id, service_id=svc1.id),
                ServiceRequestItem(service_request_id=sr2.id, service_id=svc2.id),
            ]
        )

        # Resource Exchange
        rl1 = ResourceListing(
            owner_id=stu.id,
            title="Calc",
            description="Good",
            category=ResourceCategory.ELECTRONICS,
            condition=ResourceCondition.GOOD,
            preference=ExchangePreference.LEND,
            status=ResourceStatus.AVAILABLE,
            created_at=in_range_dt,
            updated_at=in_range_dt,
        )
        db.session.add(rl1)
        db.session.flush()
        db.session.add(
            ResourceRequest(
                listing_id=rl1.id,
                requester_id=hod.id,
                message="Borrow",
                status=ResourceRequestStatus.RETURNED,
                created_at=in_range_dt,
                updated_at=in_range_dt,
            )
        )
        db.session.add(
            ResourceReport(
                listing_id=rl1.id,
                reporter_id=hod.id,
                reason="Check",
                status=ReportStatus.OPEN,
                created_at=in_range_dt,
                updated_at=in_range_dt,
            )
        )

        # Academic Resources
        ar1 = AcademicResource(
            uploader_id=stu.id,
            department_id=dept_id,
            semester=4,
            subject_code="CS401",
            subject_name="OS",
            title="OS Notes",
            description="Clean",
            resource_type=AcademicResourceType.NOTES,
            file_filename="os_notes.pdf",
            original_filename="os_notes.pdf",
            file_extension=".pdf",
            file_size_bytes=2048,
            mime_type="application/pdf",
            download_count=12,
            status=AcademicResourceStatus.ACTIVE,
            is_verified=True,
            created_at=in_range_dt,
            updated_at=in_range_dt,
        )
        ar2 = AcademicResource(
            uploader_id=stu.id,
            department_id=dept_id,
            semester=4,
            subject_code="CS402",
            subject_name="DBMS",
            title="DBMS Notes",
            description="Draft",
            resource_type=AcademicResourceType.STUDY_MATERIAL,
            file_filename="dbms.txt",
            original_filename="dbms.txt",
            file_extension=".txt",
            file_size_bytes=512,
            mime_type="text/plain",
            download_count=3,
            status=AcademicResourceStatus.ACTIVE,
            is_verified=False,
            created_at=in_range_dt,
            updated_at=in_range_dt,
        )
        db.session.add_all([ar1, ar2])
        db.session.flush()
        db.session.add(
            AcademicResourceReport(
                academic_resource_id=ar2.id,
                reporter_id=hod.id,
                reason="Duplicate",
                status=ReportStatus.OPEN,
                created_at=in_range_dt,
                updated_at=in_range_dt,
            )
        )

        # Lost & Found
        lf1 = LostFoundItem(
            reporter_id=stu.id,
            report_type=LostFoundType.FOUND,
            item_name="ID Card",
            description="Found near gate",
            category=LostFoundCategory.ID_CARD,
            incident_date=date(2026, 12, 10),
            location_hint="Gate",
            status=LostFoundItemStatus.RESOLVED,
            created_at=in_range_dt,
            updated_at=in_range_dt,
            resolved_at=datetime(2026, 12, 10, 22, 0, 0, tzinfo=timezone.utc),
        )
        lf2 = LostFoundItem(
            reporter_id=hod.id,
            report_type=LostFoundType.LOST,
            item_name="Keys",
            description="Lost keys",
            category=LostFoundCategory.KEYS,
            incident_date=date(2026, 12, 10),
            location_hint="Lab",
            status=LostFoundItemStatus.OPEN,
            created_at=in_range_dt,
            updated_at=in_range_dt,
        )
        db.session.add_all([lf1, lf2])
        db.session.flush()
        db.session.add(
            LostFoundClaim(
                item_id=lf1.id,
                claimant_id=hod.id,
                verification_answer="SECRET_ANSWER_DO_NOT_LEAK",
                status=ClaimStatus.RESOLVED,
                is_suspicious=True,
                created_at=in_range_dt,
                updated_at=in_range_dt,
            )
        )

        # Ride Sharing
        ride = Ride(
            owner_id=hod.id,
            pickup_name="Main Gate",
            pickup_lat=11.0,
            pickup_lng=75.0,
            destination_name="Town",
            destination_lat=11.1,
            destination_lng=75.1,
            departure_date=date(2026, 12, 15),
            departure_time=time(17, 0),
            vehicle_details="Car",
            total_seats=4,
            available_seats=1,
            route_verified=True,
            status=RideStatus.ACTIVE,
            created_at=in_range_dt,
            updated_at=in_range_dt,
        )
        db.session.add(ride)
        db.session.flush()
        db.session.add(
            RideRequest(
                ride_id=ride.id,
                passenger_id=stu.id,
                seats_requested=3,
                status=RideRequestStatus.APPROVED,
                created_at=in_range_dt,
                updated_at=in_range_dt,
            )
        )

        # Campus Bulletin
        bl = Bulletin(
            content_type=BulletinType.NOTICE,
            title="Exam Notice",
            description="Details",
            category="ACADEMIC",
            author_id=hod.id,
            department_id=dept_id,
            target_audience="ALL",
            published_at=in_range_dt,
            expires_at=datetime(2026, 12, 31, 23, 0, 0, tzinfo=timezone.utc),
            status=BulletinStatus.PUBLISHED,
            created_at=in_range_dt,
            updated_at=in_range_dt,
        )
        db.session.add(bl)
        db.session.flush()
        db.session.add(NoticeDetail(bulletin_id=bl.id, priority=NoticePriority.IMPORTANT, is_pinned=True))
        db.session.add(BulletinRead(bulletin_id=bl.id, user_id=stu.id, read_at=in_range_dt))

        # Notifications: 1 read (2h), 1 unread
        db.session.add_all(
            [
                Notification(
                    user_id=stu.id,
                    category="REPUTATION",
                    title="Pts",
                    message="Earned",
                    is_read=True,
                    read_at=datetime(2026, 12, 10, 14, 0, 0, tzinfo=timezone.utc),
                    created_at=in_range_dt,
                ),
                Notification(
                    user_id=stu.id,
                    category="REPUTATION",
                    title="Unread",
                    message="Unread msg",
                    is_read=False,
                    created_at=in_range_dt,
                ),
            ]
        )

        # Reputation aggregates: 1 awarded (+20), 1 revoked (+10)
        db.session.add_all(
            [
                ContributionEvent(
                    user_id=stu.id,
                    rule_code="ACADEMIC_RESOURCE_VERIFIED",
                    module="ACADEMIC_RESOURCES",
                    points_awarded=20,
                    source_entity_type="academic_resource",
                    source_entity_id=ar1.id,
                    summary="Verified OS Notes",
                    status=ContributionStatus.AWARDED,
                    created_at=in_range_dt,
                ),
                ContributionEvent(
                    user_id=stu.id,
                    rule_code="RESOURCE_LEND_OWNER",
                    module="RESOURCE_EXCHANGE",
                    points_awarded=10,
                    source_entity_type="resource_request",
                    source_entity_id=1,
                    summary="Revoked lend",
                    status=ContributionStatus.REVOKED,
                    created_at=in_range_dt,
                ),
            ]
        )
        db.session.commit()

    admin_tok = _login(client, seed_users["admin_email"])
    qs = "?date_from=2026-12-10&date_to=2026-12-10"

    # Privacy check across all 5 endpoints + string leak check
    payloads = {}
    for path in ANALYTICS_ENDPOINTS:
        resp = client.get(f"{path}{qs}", headers=_auth(admin_tok))
        assert resp.status_code == 200
        data = resp.get_json()["data"]
        _assert_no_forbidden_keys(data)
        dumped = json.dumps(data)
        for secret in (
            seed_users["student_email"],
            seed_users["hod_email"],
            seed_users["admin_email"],
            "PRIVATE_COMPLAINT_TEXT_SECRET",
            "SECRET_ANSWER_DO_NOT_LEAK",
            "SHOULD_BE_EXCLUDED",
        ):
            assert secret not in dumped, f"Leaked sensitive string '{secret}' in {path}"
        payloads[path] = data

    # Complaints half-open date boundary check & exact metrics
    comp = payloads["/api/v1/analytics/complaints"]
    assert comp["total"] == 2
    assert comp["resolved_count"] == 1
    assert comp["reopened_count"] == 1
    assert comp["unassigned_count"] == 1
    assert comp["resolution_rate_pct"] == 50.0
    assert comp["avg_resolution_hours"] == 4.0
    assert any(d["code"] == "UNASSIGNED" and d["count"] == 1 for d in comp["by_department"])

    # Services exact rates & turnaround
    svc = payloads["/api/v1/analytics/services"]
    assert svc["total"] == 4
    assert svc["rates"] == {
        "approval_rate_pct": 25.0,
        "rejection_rate_pct": 25.0,
        "cancellation_rate_pct": 25.0,
    }
    assert svc["avg_decision_hours"] == 4.0  # avg(2h, 6h)
    assert svc["catalogue"] == {"active_services": 2, "inactive_services": 1}
    assert svc["top_services"][0]["name"] == "Seminar Hall"
    assert svc["top_services"][0]["request_count"] == 2

    # Modules exact breakdowns
    mods = payloads["/api/v1/analytics/modules"]
    assert mods["resource_exchange"]["total_listings"] == 1
    assert mods["resource_exchange"]["total_requests"] == 1
    assert mods["resource_exchange"]["open_reports"] == 1

    assert mods["academic_resources"]["total_uploads"] == 2
    assert mods["academic_resources"]["verified_count"] == 1
    assert mods["academic_resources"]["verification_rate_pct"] == 50.0
    assert mods["academic_resources"]["all_time_downloads"] == 15
    assert mods["academic_resources"]["downloads_scope"] == "ALL_TIME"
    assert mods["academic_resources"]["total_storage_bytes"] == 2560
    assert mods["academic_resources"]["open_reports"] == 1

    assert mods["lost_found"]["total_items"] == 2
    assert mods["lost_found"]["resolved_count"] == 1
    assert mods["lost_found"]["resolution_rate_pct"] == 50.0
    assert mods["lost_found"]["avg_resolution_hours"] == 10.0
    assert mods["lost_found"]["suspicious_claims_count"] == 1

    assert mods["ride_sharing"]["total_seats"] == 4
    assert mods["ride_sharing"]["seats_booked"] == 3
    assert mods["ride_sharing"]["seat_utilization_pct"] == 75.0
    assert mods["ride_sharing"]["verified_routes_pct"] == 100.0

    assert mods["bulletins"]["pinned_notices"] == 1
    assert mods["bulletins"]["recorded_reads"] == 1
    assert mods["bulletins"]["unique_readers"] == 1

    assert mods["notifications"]["read_rate_pct"] == 50.0
    assert mods["notifications"]["avg_read_hours"] == 2.0

    assert mods["reputation"]["awarded_events"] == 1
    assert mods["reputation"]["revoked_events"] == 1
    assert mods["reputation"]["total_awarded_points"] == 20
    assert mods["reputation"]["contributing_students_count"] == 1
    assert mods["reputation"]["by_module"][0] == {
        "module": "ACADEMIC_RESOURCES",
        "events": 1,
        "points": 20,
    }

    # Overview trends reflect exact single observed day 2026-12-10
    ov = payloads["/api/v1/analytics/overview"]
    assert ov["academic_resources"]["all_time_downloads"] == 15
    assert ov["notifications"]["read_rate_pct"] == 50.0
    assert len(ov["activity_trends"]) == 1
    day = ov["activity_trends"][0]
    assert day["date"] == "2026-12-10"
    assert day["complaints"] == 2
    assert day["service_requests"] == 4
    assert day["contributions"] == 1
