import json
from typing import Any

import redis.asyncio as redis

from app.config import settings

redis_pool = redis.from_url(settings.redis_url, decode_responses=True)


async def get_redis() -> redis.Redis:
    return redis_pool


async def cache_get_json(r: redis.Redis, key: str) -> Any | None:
    raw = await r.get(key)
    return json.loads(raw) if raw else None


async def cache_set_json(r: redis.Redis, key: str, value: Any, ttl: int | None = None) -> None:
    await r.set(key, json.dumps(value, default=str), ex=ttl or settings.cache_ttl_seconds)


async def invalidate_tenant_geo_cache(r: redis.Redis, tenant_id: str) -> None:
    """Invalidates cached viewport/detail queries for a tenant after spatial mutations."""
    cursor = 0
    pattern = f"geo:{tenant_id}:*"
    while True:
        cursor, keys = await r.scan(cursor=cursor, match=pattern, count=100)
        if keys:
            await r.delete(*keys)
        if cursor == 0:
            break