"""Configurable Nominatim geocoding and OSRM driving route service with DB caching."""

from datetime import timedelta
import hashlib
import json
import math
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from flask import current_app

from app.extensions import db
from app.models.base import utcnow
from app.models.ride import GeoRouteCache
from app.utils.errors import APIError


def validate_coordinates(lat: float, lng: float, label: str = "Location") -> tuple[float, float]:
    """Ensure latitude/longitude are finite numbers within valid WGS84 bounds."""
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise APIError(
            f"{label} coordinates must be valid numbers.",
            status_code=422,
            code="INVALID_COORDINATES",
        ) from exc

    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise APIError(
            f"{label} coordinates must be finite.",
            status_code=422,
            code="INVALID_COORDINATES",
        )
    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
        raise APIError(
            f"{label} coordinates are out of valid latitude/longitude range.",
            status_code=422,
            code="INVALID_COORDINATES",
        )
    return round(lat_f, 6), round(lng_f, 6)


def _fetch_json(url: str, timeout: int = 5) -> dict | list:
    req = Request(
        url,
        headers={
            "User-Agent": current_app.config.get("OSM_USER_AGENT", "CampusSync/1.0"),
            "Accept": "application/json",
        },
    )
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_cached(cache_key: str) -> dict | None:
    entry = GeoRouteCache.query.filter_by(cache_key=cache_key).first()
    if entry is None:
        return None

    now = utcnow()
    expires = entry.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=now.tzinfo)
    if expires < now:
        db.session.delete(entry)
        db.session.commit()
        return None

    return json.loads(entry.payload_json)


def _store_cache(cache_key: str, cache_type: str, payload: dict) -> None:
    ttl_hours = int(current_app.config.get("OSM_CACHE_TTL_HOURS", 24))
    expires_at = utcnow() + timedelta(hours=ttl_hours)

    existing = GeoRouteCache.query.filter_by(cache_key=cache_key).first()
    if existing:
        existing.payload_json = json.dumps(payload)
        existing.expires_at = expires_at
    else:
        db.session.add(
            GeoRouteCache(
                cache_key=cache_key,
                cache_type=cache_type,
                payload_json=json.dumps(payload),
                expires_at=expires_at,
            )
        )
    db.session.commit()


def geocode_place(query: str) -> dict:
    """Resolve a place name into candidate coordinates via Nominatim with caching & fallback."""
    cleaned = (query or "").strip()
    if len(cleaned) < 2:
        raise APIError(
            "Search query must be at least 2 characters.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    cache_key = hashlib.sha256(f"geo:{cleaned.lower()}".encode("utf-8")).hexdigest()
    cached = _get_cached(cache_key)
    if cached is not None:
        return {**cached, "cached": True}

    base_url = current_app.config.get(
        "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
    ).rstrip("/")
    url = f"{base_url}/search?format=jsonv2&limit=5&q={quote(cleaned)}"

    try:
        raw_results = _fetch_json(url, timeout=5)
        results = [
            {
                "display_name": item.get("display_name", cleaned),
                "lat": round(float(item["lat"]), 6),
                "lng": round(float(item["lon"]), 6),
            }
            for item in raw_results
            if "lat" in item and "lon" in item
        ]
        payload = {
            "available": True,
            "provider": "Nominatim",
            "results": results,
            "warning": None,
        }
        _store_cache(cache_key, "GEOCODE", payload)
        return {**payload, "cached": False}
    except (URLError, TimeoutError, OSError, ValueError, KeyError) as exc:
        current_app.logger.warning("Nominatim geocoding unavailable: %s", exc)
        return {
            "available": False,
            "provider": "Nominatim",
            "results": [],
            "cached": False,
            "warning": "Geocoding provider is currently unavailable. Click directly on the map to set coordinates.",
        }


def _format_osrm_step(step: dict) -> dict:
    maneuver = step.get("maneuver") or {}
    m_type = (maneuver.get("type") or "continue").replace("_", " ")
    modifier = (maneuver.get("modifier") or "").replace("_", " ")
    road_name = (step.get("name") or "").strip()

    if m_type == "depart":
        text = f"Start on {road_name}" if road_name else "Depart from pickup point"
    elif m_type == "arrive":
        text = "Arrive at destination"
    else:
        action = f"{m_type.capitalize()} {modifier}".strip()
        text = f"{action} onto {road_name}" if road_name else action

    return {
        "instruction": text,
        "distance_m": round(float(step.get("distance", 0))),
        "duration_s": round(float(step.get("duration", 0))),
        "road_name": road_name or None,
    }


def calculate_driving_route(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> dict:
    """Calculate a driving route via OSRM with caching and honest failure fallback."""
    p_lat, p_lng = validate_coordinates(pickup_lat, pickup_lng, "Pickup")
    d_lat, d_lng = validate_coordinates(dest_lat, dest_lng, "Destination")

    if p_lat == d_lat and p_lng == d_lng:
        raise APIError(
            "Pickup and destination coordinates cannot be identical.",
            status_code=422,
            code="INVALID_COORDINATES",
        )

    cache_key = hashlib.sha256(
        f"route_v2:{p_lat:.5f},{p_lng:.5f}->{d_lat:.5f},{d_lng:.5f}".encode("utf-8")
    ).hexdigest()
    cached = _get_cached(cache_key)
    if cached is not None:
        return {**cached, "cached": True}

    osrm_base = current_app.config.get(
        "OSRM_BASE_URL", "https://router.project-osrm.org"
    ).rstrip("/")
    url = (
        f"{osrm_base}/route/v1/driving/"
        f"{p_lng},{p_lat};{d_lng},{d_lat}?overview=full&geometries=geojson&steps=true"
    )

    try:
        data = _fetch_json(url, timeout=6)
        routes = data.get("routes") if isinstance(data, dict) else None
        if not routes:
            raise ValueError("No driving route returned by OSRM.")

        primary = routes[0]
        coords_lng_lat = primary["geometry"]["coordinates"]
        # Convert GeoJSON [lng, lat] pairs to Leaflet [lat, lng] pairs.
        geometry_lat_lng = [
            [round(float(pt[1]), 6), round(float(pt[0]), 6)] for pt in coords_lng_lat
        ]
        distance_km = round(float(primary["distance"]) / 1000.0, 2)
        duration_min = round(float(primary["duration"]) / 60.0, 1)

        legs = primary.get("legs") or []
        raw_steps = legs[0].get("steps", []) if legs else []
        steps = [_format_osrm_step(s) for s in raw_steps]

        payload = {
            "available": True,
            "verified": True,
            "provider": "OSRM",
            "distance_km": distance_km,
            "duration_min": duration_min,
            "geometry": geometry_lat_lng,
            "steps": steps,
            "warning": None,
        }
        _store_cache(cache_key, "ROUTE", payload)
        return {**payload, "cached": False}
    except (URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
        current_app.logger.warning("OSRM routing unavailable: %s", exc)
        # Never fabricate route geometry, distance, or duration when routing fails.
        return {
            "available": False,
            "verified": False,
            "provider": "OSRM",
            "distance_km": None,
            "duration_min": None,
            "geometry": None,
            "steps": [],
            "cached": False,
            "warning": "Routing provider unavailable. You may still publish the ride with marker locations without a verified driving route.",
        }
