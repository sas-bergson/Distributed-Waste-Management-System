import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.sql import build_viewport_sql
from app.schemas.viewport import Bounds


class WasteLocationReader(Protocol):
    async def fetch(
        self, bounds: Bounds, max_features: int
    ) -> tuple[list[dict[str, Any]], bool]: ...


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.isoformat().replace("+00:00", "Z")


def row_to_feature(row: Mapping[Any, Any]) -> dict[str, Any]:
    geometry = row["geometry"]
    if isinstance(geometry, str):
        geometry = json.loads(geometry)
    reported_at = row["reported_at"]
    reported = _iso(reported_at) if isinstance(reported_at, datetime) else str(reported_at)
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "id": str(row["id"]),
            "amount_bucket": row["amount_bucket"],
            "waste_type": row["waste_type"],
            "road_condition": row["road_condition"],
            "reported_at": reported,
        },
    }


class PostgisWasteLocationReader:
    """Read-only viewport query against the locations schema.

    Feature 21 owns the canonical migration. This reader expects
    ``<schema>.<table>`` with a geometry column ``geom`` (SRID 4326) and a GiST index.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        schema: str,
        table: str,
    ) -> None:
        self._session_factory = session_factory
        self._sql = build_viewport_sql(schema, table)

    async def fetch(
        self, bounds: Bounds, max_features: int
    ) -> tuple[list[dict[str, Any]], bool]:
        statement = text(self._sql)
        params = {
            "min_lon": bounds.min_lon,
            "min_lat": bounds.min_lat,
            "max_lon": bounds.max_lon,
            "max_lat": bounds.max_lat,
            "limit": max_features + 1,
        }
        async with self._session_factory() as session:
            result = await session.execute(statement, params)
            rows = result.mappings().all()
        truncated = len(rows) > max_features
        features = [row_to_feature(row) for row in rows[:max_features]]
        return features, truncated
