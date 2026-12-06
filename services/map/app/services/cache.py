from typing import Protocol

from app.schemas.viewport import Bounds


class AsyncKeyValue(Protocol):
    async def get(self, key: str) -> str | None: ...

    async def set(self, key: str, value: str, ex: int | None = None) -> None: ...


class ViewportCache:
    """Redis-backed viewport cache. A TTL of 0 disables both reads and writes."""

    def __init__(self, store: AsyncKeyValue, ttl_seconds: int) -> None:
        if ttl_seconds < 0:
            raise ValueError("ttl_seconds must be >= 0")
        self._store = store
        self.ttl_seconds = ttl_seconds

    @property
    def enabled(self) -> bool:
        return self.ttl_seconds > 0

    def make_key(self, bounds: Bounds, zoom: int | None) -> str:
        zoom_part = "na" if zoom is None else str(zoom)
        return (
            "viewport:"
            f"{bounds.min_lon!r}:"
            f"{bounds.min_lat!r}:"
            f"{bounds.max_lon!r}:"
            f"{bounds.max_lat!r}:"
            f"{zoom_part}"
        )

    async def get(self, key: str) -> str | None:
        if not self.enabled:
            return None
        return await self._store.get(key)

    async def set(self, key: str, value: str) -> None:
        if not self.enabled:
            return
        await self._store.set(key, value, ex=self.ttl_seconds)
