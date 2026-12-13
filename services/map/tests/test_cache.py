import pytest

from app.schemas.viewport import Bounds
from app.services.cache import ViewportCache
from tests.fakes import MemoryStore


def test_key_preserves_exact_bounds() -> None:
    cache = ViewportCache(MemoryStore(), ttl_seconds=15)
    near = Bounds(0.0200004, 0.0200004, 0.100004, 0.100004)
    same = Bounds(0.02, 0.02, 0.1, 0.1)
    other_zoom = cache.make_key(same, zoom=12)
    assert cache.make_key(near, zoom=None) != cache.make_key(same, zoom=None)
    assert cache.make_key(same, zoom=None) == "viewport:0.02:0.02:0.1:0.1:na"
    assert other_zoom.endswith(":12")
    assert other_zoom != cache.make_key(same, zoom=None)


@pytest.mark.asyncio
async def test_ttl_zero_does_not_touch_the_store() -> None:
    store = MemoryStore()
    cache = ViewportCache(store, ttl_seconds=0)
    key = cache.make_key(Bounds(0, 0, 1, 1), zoom=None)
    assert cache.enabled is False
    assert await cache.get(key) is None
    await cache.set(key, "body")
    assert store.reads == 0
    assert store.writes == 0


@pytest.mark.asyncio
async def test_set_uses_configured_ttl() -> None:
    store = MemoryStore()
    cache = ViewportCache(store, ttl_seconds=15)
    key = cache.make_key(Bounds(0, 0, 1, 1), zoom=3)
    await cache.set(key, '{"truncated": false}')
    assert await cache.get(key) == '{"truncated": false}'
    assert store.last_ttl == 15
