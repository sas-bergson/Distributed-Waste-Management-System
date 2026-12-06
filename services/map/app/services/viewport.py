import json
import logging
from dataclasses import dataclass
from typing import Any, Literal

from app.db.reader import WasteLocationReader
from app.schemas.viewport import Bounds
from app.services.cache import ViewportCache

logger = logging.getLogger("dwms.map")

CacheStatus = Literal["HIT", "MISS", "BYPASS"]


class ViewportStoreError(Exception):
    """The spatial store could not answer the viewport query."""


@dataclass(frozen=True, slots=True)
class ViewportResult:
    collection: dict[str, Any]
    truncated: bool
    cache_status: CacheStatus


class ViewportService:
    def __init__(
        self,
        cache: ViewportCache,
        reader: WasteLocationReader,
        max_features: int,
    ) -> None:
        self._cache = cache
        self._reader = reader
        self._max_features = max_features

    async def load(self, bounds: Bounds, zoom: int | None) -> ViewportResult:
        key = self._cache.make_key(bounds, zoom)
        status: CacheStatus = "MISS"

        if self._cache.enabled:
            try:
                cached = await self._cache.get(key)
            except Exception:
                logger.warning("viewport cache read failed; querying the store", exc_info=True)
                cached = None
                status = "BYPASS"
            if cached is not None:
                payload = json.loads(cached)
                cached_collection = payload["collection"]
                truncated = bool(payload["truncated"])
                return ViewportResult(cached_collection, truncated, "HIT")
        else:
            status = "BYPASS"

        try:
            features, truncated = await self._reader.fetch(bounds, self._max_features)
        except Exception as exc:
            raise ViewportStoreError("viewport store unavailable") from exc

        collection: dict[str, Any] = {"type": "FeatureCollection", "features": features}
        if status != "BYPASS":
            body = json.dumps({"truncated": truncated, "collection": collection})
            try:
                await self._cache.set(key, body)
            except Exception:
                logger.warning("viewport cache write failed", exc_info=True)
                status = "BYPASS"
        return ViewportResult(collection, truncated, status)
