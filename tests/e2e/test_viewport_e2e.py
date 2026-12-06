"""End-to-end contract tests for Feature 24: Map viewport endpoint & Redis cache.

Targets the running Map Service (default ``http://localhost:8002``, override via
``MAP_BASE_URL``). Designed as the initial failing E2E suite on
``test/obj2/viewport-e2e`` until Feature 21 (PostGIS) and Feature 24
(``services/map``) are running together.
"""

from __future__ import annotations

import os
import time
from typing import Any

import httpx
import pytest

MAP_BASE_URL = os.getenv("MAP_BASE_URL", "http://localhost:8002").rstrip("/")

VALID_AMOUNT_BUCKETS = {"empty", "low", "moderate", "high", "overflow", "unknown"}
VALID_ROAD_CONDITIONS = {"good", "degraded", "unpaved", "impassable"}


def _client() -> httpx.Client:
    return httpx.Client(base_url=MAP_BASE_URL, timeout=5.0)


def _unique_bbox() -> dict[str, float]:
    # Vary min_lon slightly per run so repeated local test runs hit an uncached key.
    offset = (int(time.time() * 1000) % 1000) * 1e-6
    return {
        "min_lon": round(9.20 + offset, 6),
        "min_lat": 4.00,
        "max_lon": round(9.35 + offset, 6),
        "max_lat": 4.15,
    }


def test_map_service_healthz() -> None:
    """GET /healthz reports healthy map service status."""
    with _client() as client:
        resp = client.get("/healthz")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "map"}


def test_viewport_returns_valid_geojson_feature_collection() -> None:
    """GET /v1/viewport returns GeoJSON FeatureCollection matching OpenAPI schema."""
    bbox = _unique_bbox()
    with _client() as client:
        resp = client.get("/v1/viewport", params={**bbox, "zoom": 13})

    assert resp.status_code == 200
    assert "application/geo+json" in resp.headers.get("content-type", "")
    assert resp.headers.get("X-Cache") in {"HIT", "MISS", "BYPASS"}
    assert resp.headers.get("X-Truncated") in {"true", "false"}

    body: dict[str, Any] = resp.json()
    assert body.get("type") == "FeatureCollection"
    features = body.get("features")
    assert isinstance(features, list)

    for feature in features:
        assert feature.get("type") == "Feature"
        geometry = feature.get("geometry", {})
        assert geometry.get("type") == "Point"
        coords = geometry.get("coordinates", [])
        assert len(coords) == 2
        lon, lat = coords
        assert bbox["min_lon"] <= lon <= bbox["max_lon"]
        assert bbox["min_lat"] <= lat <= bbox["max_lat"]

        props = feature.get("properties", {})
        for key in ("id", "amount_bucket", "waste_type", "road_condition", "reported_at"):
            assert key in props
        assert props["amount_bucket"] in VALID_AMOUNT_BUCKETS
        assert props["road_condition"] in VALID_ROAD_CONDITIONS


def test_viewport_cache_miss_then_hit() -> None:
    """Identical viewport queries transition from X-Cache: MISS to X-Cache: HIT."""
    params = {**_unique_bbox(), "zoom": 14}
    with _client() as client:
        first = client.get("/v1/viewport", params=params)
        second = client.get("/v1/viewport", params=params)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.headers.get("X-Cache") == "MISS"
    assert "public, max-age=" in first.headers.get("Cache-Control", "")
    assert second.headers.get("X-Cache") == "HIT"
    assert first.json() == second.json()


def test_viewport_cache_separates_zoom_levels() -> None:
    """Different zoom values for the same bounding box use distinct cache keys."""
    bbox = _unique_bbox()
    with _client() as client:
        zoom_12 = client.get("/v1/viewport", params={**bbox, "zoom": 12})
        zoom_15 = client.get("/v1/viewport", params={**bbox, "zoom": 15})

    assert zoom_12.status_code == 200
    assert zoom_15.status_code == 200
    assert zoom_12.headers.get("X-Cache") == "MISS"
    assert zoom_15.headers.get("X-Cache") == "MISS"


@pytest.mark.parametrize(
    "params",
    [
        {"min_lat": 4.0, "max_lon": 9.3, "max_lat": 4.2},
        {"min_lon": 9.5, "min_lat": 4.0, "max_lon": 9.2, "max_lat": 4.2},
        {"min_lon": 9.2, "min_lat": 4.5, "max_lon": 9.5, "max_lat": 4.2},
        {"min_lon": -181.0, "min_lat": 4.0, "max_lon": 9.5, "max_lat": 4.2},
        {"min_lon": 9.2, "min_lat": 4.0, "max_lon": 181.0, "max_lat": 4.2},
        {"min_lon": 9.2, "min_lat": -91.0, "max_lon": 9.5, "max_lat": 4.2},
        {"min_lon": 9.2, "min_lat": 4.0, "max_lon": 9.5, "max_lat": 91.0},
        {"min_lon": 9.2, "min_lat": 4.0, "max_lon": 9.5, "max_lat": 4.2, "zoom": -1},
        {"min_lon": 9.2, "min_lat": 4.0, "max_lon": 9.5, "max_lat": 4.2, "zoom": 23},
    ],
)
def test_viewport_validation_rejects_invalid_bounds_and_zoom(
    params: dict[str, float | int],
) -> None:
    """Out-of-range, inverted, or missing viewport bounds return HTTP 422."""
    with _client() as client:
        resp = client.get("/v1/viewport", params=params)

    assert resp.status_code == 422
    assert "detail" in resp.json()
