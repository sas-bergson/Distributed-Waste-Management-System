"""In-memory stand-ins for Redis and the PostGIS reader."""

from typing import Any

from app.schemas.viewport import Bounds


class MemoryStore:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.writes = 0
        self.reads = 0

    async def get(self, key: str) -> str | None:
        self.reads += 1
        return self.values.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.writes += 1
        self.values[key] = value
        self.last_ttl = ex


class BoomStore:
    async def get(self, key: str) -> str | None:
        raise ConnectionError("redis down")

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        raise ConnectionError("redis down")


class FakeReader:
    def __init__(self, features: list[dict[str, Any]] | None = None, fail: bool = False) -> None:
        self.features = features or []
        self.fail = fail
        self.calls = 0
        self.last_limit: int | None = None
        self.last_bounds: Bounds | None = None

    async def fetch(
        self, bounds: Bounds, max_features: int
    ) -> tuple[list[dict[str, Any]], bool]:
        self.calls += 1
        self.last_limit = max_features
        self.last_bounds = bounds
        if self.fail:
            raise RuntimeError("database unavailable")
        return self.features[:max_features], len(self.features) > max_features


def feature(feature_id: str, lon: float = 0.02, lat: float = 0.02) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {
            "id": feature_id,
            "amount_bucket": "low",
            "waste_type": "organic",
            "road_condition": "good",
            "reported_at": "2026-12-01T10:00:00Z",
        },
    }
