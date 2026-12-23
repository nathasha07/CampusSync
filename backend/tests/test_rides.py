"""Phase 7 tests for Ride Sharing, OSM/OSRM routing, caching, fallbacks, and seat transactions."""

from datetime import date, timedelta
from urllib.error import URLError

from app import create_app
from app.extensions import db, limiter
from app.models import SystemRole, User, UserProfile
from app.utils.security import hash_password


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_route_preview_caching_invalid_coords_and_fallback(client, seed_users, monkeypatch):
    driver_token = _login(client, seed_users["lecturer_email"], "Campus@1234")

    # 1. Invalid coordinates rejected cleanly
    bad_coords = client.post(
        "/api/v1/rides/route-preview",
        headers=_auth(driver_token),
        json={
            "pickup_lat": 95.0,
            "pickup_lng": 75.5,
            "destination_lat": 11.25,
            "destination_lng": 75.78,
        },
    )
    assert bad_coords.status_code == 422
    assert bad_coords.get_json()["error"]["code"] == "INVALID_COORDINATES"

    same_coords = client.post(
        "/api/v1/rides/route-preview",
        headers=_auth(driver_token),
        json={
            "pickup_lat": 11.25,
            "pickup_lng": 75.78,
            "destination_lat": 11.25,
            "destination_lng": 75.78,
        },
    )
    assert same_coords.status_code == 422

    # 2. Successful OSRM response is converted and cached
    calls = {"count": 0}

    def fake_osrm(url: str, timeout: int = 6):
        calls["count"] += 1
        return {
            "routes": [
                {
                    "distance": 12450.0,
                    "duration": 1320.0,
                    "geometry": {
                        "coordinates": [[75.7804, 11.2588], [75.8100, 11.2900]]
                    },
                    "legs": [
                        {
                            "steps": [
                                {
                                    "maneuver": {"type": "depart"},
                                    "name": "Campus Road",
                                    "distance": 500,
                                    "duration": 60,
                                },
                                {
                                    "maneuver": {"type": "arrive"},
                                    "name": "",
                                    "distance": 0,
                                    "duration": 0,
                                },
                            ]
                        }
                    ],
                }
            ]
        }

    monkeypatch.setattr("app.services.routing_service._fetch_json", fake_osrm)

    first = client.post(
        "/api/v1/rides/route-preview",
        headers=_auth(driver_token),
        json={
            "pickup_lat": 11.2588,
            "pickup_lng": 75.7804,
            "destination_lat": 11.2900,
            "destination_lng": 75.8100,
        },
    )
    assert first.status_code == 200
    first_data = first.get_json()["data"]
    assert first_data["verified"] is True
    assert first_data["distance_km"] == 12.45
    assert first_data["duration_min"] == 22.0
    assert first_data["geometry"] == [[11.2588, 75.7804], [11.29, 75.81]]
    assert len(first_data["steps"]) == 2
    assert first_data["steps"][0]["instruction"] == "Start on Campus Road"
    assert first_data["cached"] is False

    # Second identical call hits GeoRouteCache without calling provider again
    second = client.post(
        "/api/v1/rides/route-preview",
        headers=_auth(driver_token),
        json={
            "pickup_lat": 11.2588,
            "pickup_lng": 75.7804,
            "destination_lat": 11.2900,
            "destination_lng": 75.8100,
        },
    )
    assert second.status_code == 200
    assert second.get_json()["data"]["cached"] is True
    assert calls["count"] == 1

    # 3. Unavailable routing provider never fabricates route and allows ride save
    def failing_osrm(url: str, timeout: int = 6):
        raise URLError("OSRM down")

    monkeypatch.setattr("app.services.routing_service._fetch_json", failing_osrm)
    fallback_preview = client.post(
        "/api/v1/rides/route-preview",
        headers=_auth(driver_token),
        json={
            "pickup_lat": 11.10,
            "pickup_lng": 75.70,
            "destination_lat": 11.35,
            "destination_lng": 75.85,
        },
    )
    assert fallback_preview.status_code == 200
    fb = fallback_preview.get_json()["data"]
    assert fb["available"] is False
    assert fb["verified"] is False
    assert fb["distance_km"] is None
    assert fb["geometry"] is None

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    create_unverified = client.post(
        "/api/v1/rides/",
        headers=_auth(driver_token),
        json={
            "pickup_name": "City Bus Stand",
            "pickup_lat": 11.10,
            "pickup_lng": 75.70,
            "destination_name": "Campus Main Gate",
            "destination_lat": 11.35,
            "destination_lng": 75.85,
            "departure_date": tomorrow,
            "departure_time": "08:30",
            "vehicle_details": "Silver Swift KL-11",
            "total_seats": 2,
        },
    )
    assert create_unverified.status_code == 201
    ride_data = create_unverified.get_json()["data"]["ride"]
    assert ride_data["route_verified"] is False
    assert ride_data["route_distance_km"] is None
    assert ride_data["route_geometry"] is None


def test_ride_booking_seat_transactions_and_cancellation(client, seed_users, monkeypatch):
    monkeypatch.setattr(
        "app.services.routing_service._fetch_json",
        lambda url, timeout=6: {
            "routes": [
                {
                    "distance": 8000,
                    "duration": 900,
                    "geometry": {"coordinates": [[75.78, 11.25], [75.80, 11.28]]},
                }
            ]
        },
    )

    driver_token = _login(client, seed_users["student_email"], "Campus@1234")
    passenger1_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    passenger2_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    ride_resp = client.post(
        "/api/v1/rides/",
        headers=_auth(driver_token),
        json={
            "pickup_name": "Town Railway Station",
            "pickup_lat": 11.25,
            "pickup_lng": 75.78,
            "destination_name": "Engineering Block",
            "destination_lat": 11.28,
            "destination_lng": 75.80,
            "departure_date": tomorrow,
            "departure_time": "09:00",
            "vehicle_details": "White i20",
            "total_seats": 1,
        },
    )
    assert ride_resp.status_code == 201
    ride_id = ride_resp.get_json()["data"]["ride"]["id"]
    assert ride_resp.get_json()["data"]["ride"]["route_verified"] is True

    # Self-booking prevented
    assert (
        client.post(
            f"/api/v1/rides/{ride_id}/requests",
            headers=_auth(driver_token),
            json={"seats_requested": 1},
        ).status_code
        == 400
    )

    # Invalid passenger pickup coordinates rejected
    bad_pin = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(passenger1_token),
        json={
            "seats_requested": 1,
            "passenger_pickup_lat": 200.0,
            "passenger_pickup_lng": 75.79,
        },
    )
    assert bad_pin.status_code == 422

    # Passenger 1 & Passenger 2 request the 1 available seat with pinned pickup location
    r1 = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(passenger1_token),
        json={
            "seats_requested": 1,
            "pickup_note": "Near gate 2",
            "passenger_pickup_name": "Medical College Junction",
            "passenger_pickup_lat": 11.268,
            "passenger_pickup_lng": 75.792,
        },
    )
    assert r1.status_code == 201
    r1_data = r1.get_json()["data"]["request"]
    assert r1_data["passenger_pickup_name"] == "Medical College Junction"
    assert r1_data["passenger_pickup_lat"] == 11.268
    assert r1_data["passenger_pickup_lng"] == 75.792
    r1_id = r1_data["id"]

    # Duplicate active request prevented
    assert (
        client.post(
            f"/api/v1/rides/{ride_id}/requests",
            headers=_auth(passenger1_token),
            json={"seats_requested": 1},
        ).status_code
        == 409
    )

    r2_id = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(passenger2_token),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]

    # Approving r1 decrements available_seats to 0 and marks ride FULL
    app1 = client.post(
        f"/api/v1/rides/requests/{r1_id}/decide",
        headers=_auth(driver_token),
        json={"action": "APPROVE"},
    )
    assert app1.status_code == 200
    assert app1.get_json()["data"]["request"]["ride_status"] == "FULL"
    assert app1.get_json()["data"]["request"]["passenger_email"] == seed_users["lecturer_email"]

    # Attempting to also approve r2 fails with 409 (prevents overbooking)
    app2 = client.post(
        f"/api/v1/rides/requests/{r2_id}/decide",
        headers=_auth(driver_token),
        json={"action": "APPROVE"},
    )
    assert app2.status_code == 409

    # Passenger 1 cancels approved request -> restores seat & status back to ACTIVE
    cancel_resp = client.post(
        f"/api/v1/rides/requests/{r1_id}/cancel",
        headers=_auth(passenger1_token),
    )
    assert cancel_resp.status_code == 200
    ride_after = client.get(f"/api/v1/rides/{ride_id}", headers=_auth(driver_token)).get_json()[
        "data"
    ]["ride"]
    assert ride_after["available_seats"] == 1
    assert ride_after["status"] == "ACTIVE"

    # HOD cannot remove ride; Admin can moderate
    assert (
        client.post(
            f"/api/v1/rides/admin/{ride_id}/moderate",
            headers=_auth(passenger2_token),
            json={"status": "REMOVED"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/rides/admin/{ride_id}/moderate",
            headers=_auth(admin_token),
            json={"status": "REMOVED", "moderation_note": "Duplicate listing"},
        ).status_code
        == 200
    )


def test_geocode_rate_limiting_triggers_429(monkeypatch):
    monkeypatch.setattr(
        "app.services.routing_service._fetch_json",
        lambda url, timeout=5: [{"display_name": "Campus", "lat": "11.25", "lon": "75.78"}],
    )
    app = create_app("testing", config_overrides={"RATELIMIT_ENABLED": True})
    try:
        with app.app_context():
            db.create_all()
            user = User(
                email="geolimit@campus.edu",
                password_hash=hash_password("Campus@1234"),
                role=SystemRole.STUDENT,
                must_change_password=False,
            )
            db.session.add(user)
            db.session.flush()
            db.session.add(UserProfile(user_id=user.id, full_name="Geo Limit"))
            db.session.commit()

            client = app.test_client()
            token = _login(client, "geolimit@campus.edu", "Campus@1234")
            for i in range(15):
                resp = client.get(
                    f"/api/v1/rides/geocode?q=Place{i}", headers=_auth(token)
                )
                assert resp.status_code == 200

            throttled = client.get("/api/v1/rides/geocode?q=Place16", headers=_auth(token))
            assert throttled.status_code == 429

            db.session.remove()
            db.drop_all()
    finally:
        limiter.reset()
        limiter.enabled = False


def test_ride_terminal_states_reject_further_transitions(app, client, seed_users):
    from datetime import time as dt_time

    from app.models.notification import Notification
    from app.models.ride import Ride, RideRequest, RideRequestStatus, RideStatus

    owner_token = _login(client, seed_users["hod_email"], "Campus@1234")
    passenger_token = _login(client, seed_users["student_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    def _create_ride(dest: str) -> int:
        with app.app_context():
            owner = User.query.filter_by(email=seed_users["hod_email"]).first()
            ride = Ride(
                owner_id=owner.id,
                pickup_name="Campus Gate",
                pickup_lat=11.0,
                pickup_lng=75.0,
                destination_name=dest,
                destination_lat=11.2,
                destination_lng=75.2,
                departure_date=date.today() + timedelta(days=2),
                departure_time=dt_time(10, 0),
                vehicle_details="Car",
                total_seats=2,
                available_seats=2,
                status=RideStatus.ACTIVE,
            )
            db.session.add(ride)
            db.session.commit()
            return ride.id

    # 1. COMPLETED ride rejects CANCELLED (owner & admin) and REMOVED (admin); keeps request APPROVED & no new notifs
    completed_id = _create_ride("Completed Terminal")
    req_id = client.post(
        f"/api/v1/rides/{completed_id}/requests",
        headers=_auth(passenger_token),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]
    assert (
        client.post(
            f"/api/v1/rides/requests/{req_id}/decide",
            headers=_auth(owner_token),
            json={"action": "APPROVE"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/rides/{completed_id}/status",
            headers=_auth(owner_token),
            json={"status": "COMPLETED"},
        ).status_code
        == 200
    )

    with app.app_context():
        notif_before_completed = Notification.query.count()

    for tok, url, payload in (
        (owner_token, f"/api/v1/rides/{completed_id}/status", {"status": "CANCELLED"}),
        (admin_token, f"/api/v1/rides/{completed_id}/status", {"status": "CANCELLED"}),
        (admin_token, f"/api/v1/rides/{completed_id}/status", {"status": "COMPLETED"}),
        (
            admin_token,
            f"/api/v1/rides/admin/{completed_id}/moderate",
            {"status": "REMOVED", "moderation_note": "Should not apply"},
        ),
    ):
        resp = client.post(url, headers=_auth(tok), json=payload)
        assert resp.status_code == 409, f"Expected 409 for {url} {payload}, got {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "INVALID_STATE"

    with app.app_context():
        ride = db.session.get(Ride, completed_id)
        req = db.session.get(RideRequest, req_id)
        assert ride.status == RideStatus.COMPLETED
        assert ride.moderation_note is None
        assert req.status == RideRequestStatus.APPROVED
        assert Notification.query.count() == notif_before_completed

    # 2. CANCELLED ride rejects COMPLETED (owner & admin) and REMOVED (admin); keeps request CANCELLED & no new notifs
    cancelled_id = _create_ride("Cancelled Terminal")
    c_req_id = client.post(
        f"/api/v1/rides/{cancelled_id}/requests",
        headers=_auth(passenger_token),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]
    assert (
        client.post(
            f"/api/v1/rides/{cancelled_id}/status",
            headers=_auth(owner_token),
            json={"status": "CANCELLED"},
        ).status_code
        == 200
    )

    with app.app_context():
        notif_before_cancelled = Notification.query.count()

    for tok, url, payload in (
        (owner_token, f"/api/v1/rides/{cancelled_id}/status", {"status": "COMPLETED"}),
        (admin_token, f"/api/v1/rides/{cancelled_id}/status", {"status": "COMPLETED"}),
        (
            admin_token,
            f"/api/v1/rides/admin/{cancelled_id}/moderate",
            {"status": "REMOVED", "moderation_note": "Too late"},
        ),
    ):
        resp = client.post(url, headers=_auth(tok), json=payload)
        assert resp.status_code == 409
        assert resp.get_json()["error"]["code"] == "INVALID_STATE"

    with app.app_context():
        ride = db.session.get(Ride, cancelled_id)
        req = db.session.get(RideRequest, c_req_id)
        assert ride.status == RideStatus.CANCELLED
        assert ride.moderation_note is None
        assert req.status == RideRequestStatus.CANCELLED
        assert Notification.query.count() == notif_before_cancelled

    # 3. REMOVED ride rejects CANCELLED & COMPLETED (owner & admin); keeps moderation_note & no new notifs
    removed_id = _create_ride("Removed Terminal")
    r_req_id = client.post(
        f"/api/v1/rides/{removed_id}/requests",
        headers=_auth(passenger_token),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]
    assert (
        client.post(
            f"/api/v1/rides/admin/{removed_id}/moderate",
            headers=_auth(admin_token),
            json={"status": "REMOVED", "moderation_note": "Original note"},
        ).status_code
        == 200
    )

    with app.app_context():
        notif_before_removed = Notification.query.count()

    for tok, payload in (
        (owner_token, {"status": "CANCELLED"}),
        (admin_token, {"status": "CANCELLED"}),
        (owner_token, {"status": "COMPLETED"}),
        (admin_token, {"status": "COMPLETED"}),
    ):
        resp = client.post(
            f"/api/v1/rides/{removed_id}/status", headers=_auth(tok), json=payload
        )
        assert resp.status_code == 409
        assert resp.get_json()["error"]["code"] == "INVALID_STATE"

    with app.app_context():
        ride = db.session.get(Ride, removed_id)
        req = db.session.get(RideRequest, r_req_id)
        assert ride.status == RideStatus.REMOVED
        assert ride.moderation_note == "Original note"
        assert req.status == RideRequestStatus.CANCELLED
        assert Notification.query.count() == notif_before_removed

    # 4. Authorization check remains enforced before terminal state check for non-owner student
    unauth = client.post(
        f"/api/v1/rides/{completed_id}/status",
        headers=_auth(passenger_token),
        json={"status": "CANCELLED"},
    )
    assert unauth.status_code == 403
