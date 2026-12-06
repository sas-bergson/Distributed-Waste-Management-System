from datetime import UTC, datetime

from typing import Any

import pytest

from app.db.reader import PostgisWasteLocationReader, row_to_feature
from app.db.sql import build_viewport_sql, quote_identifier
from app.schemas.viewport import Bounds


def test_sql_uses_postgis_viewport_functions() -> None:
    sql = build_viewport_sql("locations", "waste_locations")
    assert "ST_Intersects" in sql
    assert "ST_MakeEnvelope" in sql
    assert "ST_AsGeoJSON" in sql
    assert "FROM locations.waste_locations" in sql
    assert "LIMIT :limit" in sql


def test_sql_rejects_injected_identifiers() -> None:
    with pytest.raises(ValueError):
        quote_identifier("locations; DROP TABLE waste_locations")
    with pytest.raises(ValueError):
        build_viewport_sql("locations", "waste_locations;--")


def test_read_model_creates_gist_index() -> None:
    from pathlib import Path

    sql = Path(__file__).resolve().parents[1].joinpath("db", "read_model.sql").read_text(
        encoding="utf-8"
    )
    assert "USING GIST (geom)" in sql
    assert "geometry(Point, 4326)" in sql


def test_row_to_feature_parses_geojson_and_timestamp() -> None:
    feature = row_to_feature(
        {
            "id": "11111111-1111-1111-1111-111111111111",
            "amount_bucket": "high",
            "waste_type": "plastic",
            "road_condition": "degraded",
            "reported_at": datetime(2026, 12, 2, 11, 0, tzinfo=UTC),
            "geometry": '{"type":"Point","coordinates":[0.05,0.05]}',
        }
    )
    assert feature["type"] == "Feature"
    assert feature["geometry"]["coordinates"] == [0.05, 0.05]
    assert feature["properties"]["reported_at"] == "2026-12-02T11:00:00Z"
    assert feature["properties"]["amount_bucket"] == "high"


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> "_Result":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows


class _Session:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.params: dict[str, Any] | None = None

    async def execute(self, statement: object, params: dict[str, Any]) -> _Result:
        self.params = params
        return _Result(self.rows)

    async def __aenter__(self) -> "_Session":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


@pytest.mark.asyncio
async def test_reader_requests_one_extra_row_to_detect_truncation() -> None:
    rows = [
        {
            "id": str(index),
            "amount_bucket": "low",
            "waste_type": "organic",
            "road_condition": "good",
            "reported_at": "2026-12-01T10:00:00Z",
            "geometry": {"type": "Point", "coordinates": [0.1, 0.1]},
        }
        for index in range(3)
    ]
    session = _Session(rows)

    def factory() -> _Session:
        return session

    reader = PostgisWasteLocationReader(factory, "locations", "waste_locations")  # type: ignore[arg-type]
    features, truncated = await reader.fetch(Bounds(0, 0, 1, 1), max_features=2)
    assert session.params is not None
    assert session.params["limit"] == 3
    assert truncated is True
    assert len(features) == 2
