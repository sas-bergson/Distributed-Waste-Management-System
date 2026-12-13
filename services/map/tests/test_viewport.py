import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app
from app.services.cache import ViewportCache
from tests.fakes import BoomStore, FakeReader, MemoryStore, feature

BOX = {"min_lon": 0, "min_lat": 0, "max_lon": 0.1, "max_lat": 0.1}


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "redis_url": "redis://localhost:6379/0",
        "map_cache_ttl_seconds": 15,
        "map_max_features_per_query": 2000,
        "locations_database_url": "postgresql+asyncpg://dwms:pw@localhost:5432/dwms",
        "locations_db_schema": "locations",
        "waste_locations_table": "waste_locations",
    }
    values.update(overrides)
    return Settings(**values, _env_file=None)  # type: ignore[arg-type]


@pytest.fixture
async def client_bundle():
    store = MemoryStore()
    reader = FakeReader([feature("a"), feature("b", 0.05, 0.05)])
    settings = _settings()
    app = create_app(settings, ViewportCache(store, settings.map_cache_ttl_seconds), reader)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, reader, store


@pytest.mark.asyncio
async def test_healthz() -> None:
    app = create_app(_settings(), ViewportCache(MemoryStore(), 15), FakeReader())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "map"}


@pytest.mark.asyncio
async def test_invalid_bbox_is_422() -> None:
    app = create_app(_settings(), ViewportCache(MemoryStore(), 15), FakeReader())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reversed_box = await client.get("/v1/viewport", params={**BOX, "min_lon": 2})
        bad_lat = await client.get("/v1/viewport", params={**BOX, "max_lat": 91})
        missing = await client.get("/v1/viewport", params={"min_lon": 0})
        bad_zoom = await client.get("/v1/viewport", params={**BOX, "zoom": 30})
    assert reversed_box.status_code == 422
    assert bad_lat.status_code == 422
    assert missing.status_code == 422
    assert bad_zoom.status_code == 422


@pytest.mark.asyncio
async def test_miss_then_hit_skips_the_database(client_bundle) -> None:
    client, reader, store = client_bundle
    first = await client.get("/v1/viewport", params=BOX)
    second = await client.get("/v1/viewport", params=BOX)

    assert first.status_code == 200
    assert first.headers["X-Cache"] == "MISS"
    assert first.headers["X-Truncated"] == "false"
    assert first.headers["content-type"].startswith("application/geo+json")
    assert first.headers["cache-control"] == "public, max-age=15"
    body = first.json()
    assert body["type"] == "FeatureCollection"
    assert [item["properties"]["id"] for item in body["features"]] == ["a", "b"]

    assert second.headers["X-Cache"] == "HIT"
    assert second.json() == body
    assert reader.calls == 1
    assert store.writes == 1


@pytest.mark.asyncio
async def test_nearby_viewports_do_not_share_cached_results(client_bundle) -> None:
    client, reader, _store = client_bundle
    first = await client.get("/v1/viewport", params=BOX)
    second = await client.get("/v1/viewport", params={**BOX, "max_lon": 0.100004})

    assert first.headers["X-Cache"] == "MISS"
    assert second.headers["X-Cache"] == "MISS"
    assert reader.calls == 2
    assert reader.last_bounds is not None
    assert reader.last_bounds.max_lon == 0.100004


@pytest.mark.asyncio
async def test_truncation_header_and_cap() -> None:
    reader = FakeReader([feature("a"), feature("b"), feature("c")])
    settings = _settings(map_max_features_per_query=2)
    app = create_app(settings, ViewportCache(MemoryStore(), 15), reader)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/viewport", params=BOX)
    assert response.status_code == 200
    assert response.headers["X-Truncated"] == "true"
    assert len(response.json()["features"]) == 2
    assert reader.last_limit == 2


@pytest.mark.asyncio
async def test_ttl_zero_bypasses_cache_and_queries_every_time() -> None:
    reader = FakeReader([feature("a")])
    store = MemoryStore()
    settings = _settings(map_cache_ttl_seconds=0)
    app = create_app(settings, ViewportCache(store, 0), reader)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get("/v1/viewport", params=BOX)
        second = await client.get("/v1/viewport", params={**BOX, "zoom": 10})
    assert first.headers["X-Cache"] == "BYPASS"
    assert first.headers["cache-control"] == "no-store"
    assert second.headers["X-Cache"] == "BYPASS"
    assert reader.calls == 2
    assert store.writes == 0


@pytest.mark.asyncio
async def test_redis_outage_still_returns_features() -> None:
    reader = FakeReader([feature("a")])
    settings = _settings()
    app = create_app(settings, ViewportCache(BoomStore(), 15), reader)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/viewport", params=BOX)
    assert response.status_code == 200
    assert response.headers["X-Cache"] == "BYPASS"
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["features"][0]["properties"]["id"] == "a"


@pytest.mark.asyncio
async def test_database_failure_is_503() -> None:
    settings = _settings()
    app = create_app(settings, ViewportCache(MemoryStore(), 15), FakeReader(fail=True))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/viewport", params=BOX)
    assert response.status_code == 503


@pytest.mark.asyncio
async def test_zoom_does_not_change_the_query_bounds(client_bundle) -> None:
    client, reader, _store = client_bundle
    await client.get("/v1/viewport", params={**BOX, "zoom": 14})
    assert reader.last_bounds is not None
    assert reader.last_bounds.max_lon == 0.1
