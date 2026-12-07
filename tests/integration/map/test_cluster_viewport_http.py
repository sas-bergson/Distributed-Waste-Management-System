"""Client-facing checks: clustering through the map service's HTTP viewport API.

These exercise the contract the dashboard (MapLibre) relies on. They are skipped
until services/map exposes a FastAPI ``app`` (Feature 24 + Feature 27 IMP).
Data-dependent assertions (cluster counts for seeded areas) belong in the
compose-backed e2e suite once Feature 21 seeding is available.
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator

import pytest

from cluster_contract import (
    CLUSTER_MAX_ZOOM,
    MAX_ZOOM,
    VIEWPORT_PATH,
    assert_valid_response,
    is_cluster,
    viewport_params,
)
from conftest import MAP_SERVICE_DIR

httpx = pytest.importorskip("httpx")
pytest.importorskip("fastapi")

BBOX = (0.0, 0.0, 0.1, 0.1)
INVERTED_BBOX = (0.1, 0.1, 0.0, 0.0)


@pytest.fixture
async def client() -> AsyncIterator["httpx.AsyncClient"]:
    if str(MAP_SERVICE_DIR) not in sys.path:
        sys.path.insert(0, str(MAP_SERVICE_DIR))
    try:
        from app.main import app  # type: ignore[import-not-found]
    except ImportError as exc:
        reason = f"map service app not available yet ({exc})"
        if os.environ.get("DWMS_REQUIRE_CLUSTER_IMPL") == "1":
            pytest.fail(reason)
        pytest.skip(reason)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://map") as ac:
        yield ac


@pytest.mark.anyio
@pytest.mark.parametrize(
    "zoom", [0, 10, CLUSTER_MAX_ZOOM, CLUSTER_MAX_ZOOM + 1, MAX_ZOOM]
)
async def test_viewport_returns_valid_clustered_geojson(
    client: "httpx.AsyncClient", zoom: int
) -> None:
    resp = await client.get(VIEWPORT_PATH, params=viewport_params(BBOX, zoom))

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith(
        ("application/geo+json", "application/json")
    )
    fc = resp.json()
    assert_valid_response(fc, zoom)
    if zoom > CLUSTER_MAX_ZOOM:
        assert not any(is_cluster(f) for f in fc["features"])


@pytest.mark.anyio
@pytest.mark.parametrize("zoom", ["-1", str(MAX_ZOOM + 1), "abc", "10.5"])
async def test_viewport_rejects_invalid_zoom(
    client: "httpx.AsyncClient", zoom: str
) -> None:
    resp = await client.get(VIEWPORT_PATH, params=viewport_params(BBOX, zoom))

    assert resp.status_code == 422


@pytest.mark.anyio
async def test_viewport_rejects_inverted_bbox(client: "httpx.AsyncClient") -> None:
    resp = await client.get(VIEWPORT_PATH, params=viewport_params(INVERTED_BBOX, 10))

    assert resp.status_code == 422
