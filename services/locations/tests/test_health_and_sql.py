import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy.dialects import postgresql

from app.main import create_app
from app.repository import BBox, Cursor, ReportFilters, build_list_query, get_repository
from app.schemas import AmountBucket
from tests.fakes import InMemoryReportRepository


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["/healthz", "/health"])
async def test_health(client: httpx.AsyncClient, repo: InMemoryReportRepository, path: str) -> None:
    ok = await client.get(path)
    assert ok.status_code == 200
    assert ok.json() == {"status": "ok", "service": "locations", "database": "reachable"}

    repo.database_up = False
    down = await client.get(path)
    assert down.status_code == 503
    assert down.json()["database"] == "unreachable"


def test_cursor_round_trip() -> None:
    cursor = Cursor(datetime(2026, 11, 27, 8, 30, tzinfo=UTC), uuid.uuid4())
    assert Cursor.decode(cursor.encode()) == cursor


def test_list_query_uses_postgis_and_district_filter() -> None:
    """The SQL the PostGIS repository sends, compiled without a database."""
    filters = ReportFilters(
        bbox=BBox(4.0, 9.6, 4.1, 9.8),
        amount_buckets=[AmountBucket.HIGH],
        cursor=Cursor(datetime(2026, 11, 27, tzinfo=UTC), uuid.uuid4()),
        limit=50,
    )
    sql = str(build_list_query(filters, "district-douala-01").compile(dialect=postgresql.dialect()))

    assert "ST_Intersects(locations.waste_reports.location, ST_MakeEnvelope(" in sql
    assert "locations.waste_reports.tenant_id = " in sql
    assert "(locations.waste_reports.created_at, locations.waste_reports.id) < " in sql
    order = "ORDER BY locations.waste_reports.created_at DESC, locations.waste_reports.id DESC"
    assert order in sql
    assert "LIMIT" in sql


def test_admin_list_query_has_no_district_filter() -> None:
    sql = str(build_list_query(ReportFilters(), None).compile(dialect=postgresql.dialect()))
    assert "tenant_id =" not in sql


@pytest.mark.anyio
async def test_unexpected_error_is_a_problem_without_internals(
    keys: tuple[bytes, str], caplog: pytest.LogCaptureFixture
) -> None:
    class BrokenRepository(InMemoryReportRepository):
        def ping(self) -> bool:
            raise RuntimeError("password=secret in a stack trace")

    app = create_app()
    app.dependency_overrides[get_repository] = BrokenRepository
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://locations") as c:
        response = await c.get("/healthz")

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Internal server error"
    assert "secret" not in response.text
    assert "unhandled error on GET /healthz" in caplog.text
