import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.health import router as health_router
from app.api.viewport import router as viewport_router
from app.config import Settings, get_settings
from app.db.reader import PostgisWasteLocationReader
from app.services.cache import AsyncKeyValue, ViewportCache


class RedisKeyValue:
    """Adapter so the cache depends on get/set, not the Redis client type."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def get(self, key: str) -> str | None:
        value = await self._client.get(key)
        if value is None:
            return None
        return str(value)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        await self._client.set(key, value, ex=ex)


def _build_cache(store: AsyncKeyValue, settings: Settings) -> ViewportCache:
    return ViewportCache(
        store,
        ttl_seconds=settings.map_cache_ttl_seconds,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    redis_client: Redis | None = None
    engine: AsyncEngine | None = None

    if app.state.cache is None:
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        app.state.cache = _build_cache(RedisKeyValue(redis_client), settings)
        app.state.redis = redis_client

    if app.state.reader is None:
        engine = create_async_engine(settings.locations_database_url)
        factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            engine, expire_on_commit=False
        )
        app.state.reader = PostgisWasteLocationReader(
            factory,
            schema=settings.locations_db_schema,
            table=settings.waste_locations_table,
        )
        app.state.engine = engine

    try:
        yield
    finally:
        if redis_client is not None:
            await redis_client.aclose()
        if engine is not None:
            await engine.dispose()


def create_app(
    settings: Settings | None = None,
    cache: ViewportCache | None = None,
    reader: object | None = None,
) -> FastAPI:
    app = FastAPI(
        title="DWMS Map Service",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = settings if settings is not None else get_settings()
    app.state.cache = cache
    app.state.reader = reader
    app.include_router(health_router)
    app.include_router(viewport_router)
    return app


app = create_app()


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run("app.main:app", host="0.0.0.0", port=8002, reload=False)


if __name__ == "__main__":
    main()
