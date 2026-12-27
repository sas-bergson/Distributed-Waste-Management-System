from datetime import timedelta
from typing import Any

from sqlalchemy import Select
from sqlalchemy.dialects import postgresql

from app.readmodel import BBox, MemoryReadModel, PollState, first_versions_query, states_query
from tests.conftest import NOW, version

T1, T2, T3 = NOW - timedelta(days=3), NOW - timedelta(days=2), NOW - timedelta(days=1)


def _model() -> MemoryReadModel:
    model = MemoryReadModel()
    model.save(
        [
            version("a", 1, bucket="low", observed=T1, updated=T1),
            version("a", 2, bucket="high", observed=T1, updated=T2),
            version("a", 3, bucket="overflow", observed=T1, updated=T3),
            version("b", 1, observed=T2, updated=T2, tenant="district-douala-02"),
            version("c", 1, observed=T2, updated=T2, lat=4.2, lon=9.9),
        ],
        PollState(watermark=T3, data_as_of=NOW),
    )
    return model


def test_state_at_an_instant_is_the_newest_version_by_then() -> None:
    model = _model()
    states = {s.id: s for s in model.states_at("district-douala-01", T2)}
    assert states["a"].version == 2
    assert set(states) == {"a", "c"}  # b belongs to another district
    assert {s.id: s.version for s in model.states_at("district-douala-01", NOW)}["a"] == 3


def test_bbox_keeps_only_locations_inside() -> None:
    box = BBox(9.6, 4.0, 9.8, 4.1)
    assert {s.id for s in _model().states_at("district-douala-01", NOW, box)} == {"a"}


def test_first_versions_are_the_oldest_seen_by_the_instant() -> None:
    firsts = _model().first_versions("district-douala-01", T1, NOW, NOW)
    assert {f.id: (f.version, f.amount_bucket) for f in firsts} == {
        "a": (1, "low"),
        "c": (1, "moderate"),
    }
    # Observed before the instant but not yet known then: left out.
    assert _model().first_versions("district-douala-01", T1, NOW, T1 - timedelta(seconds=1)) == []


def test_a_re_check_does_not_move_the_report_to_a_later_period() -> None:
    # Feature 18 (#95) lets a field agent send a later observed_at when they see the waste again.
    model = MemoryReadModel()
    model.save(
        [
            version("r", 1, bucket="low", observed=T1, updated=T1),
            version("r", 2, bucket="high", observed=T3, updated=T3),
        ],
        PollState(watermark=T3, data_as_of=NOW),
    )
    assert model.first_versions("district-douala-01", T2, NOW, NOW) == []
    firsts = model.first_versions("district-douala-01", T1, T2, NOW)
    assert [(f.id, f.version, f.amount_bucket) for f in firsts] == [("r", 1, "low")]


def test_saving_the_same_version_twice_keeps_one_copy() -> None:
    model = _model()
    duplicate = version("a", 1, bucket="empty", observed=T1, updated=T1)
    model.save([duplicate], PollState(watermark=T3, data_as_of=NOW))
    first = model.first_versions("district-douala-01", T1, NOW, NOW)
    assert {f.id: f.amount_bucket for f in first}["a"] == "low"


def _sql(query: Select[Any]) -> str:
    return str(query.compile(dialect=postgresql.dialect()))  # type: ignore[no-untyped-call]


def test_state_query_uses_distinct_on_newest_version_and_postgis_bbox() -> None:
    sql = _sql(states_query("district-douala-01", NOW, BBox(9.6, 4.0, 9.8, 4.1)))
    assert "SELECT DISTINCT ON (analytics.report_versions.id)" in sql
    assert "analytics.report_versions.tenant_id = " in sql
    assert "analytics.report_versions.updated_at <= " in sql
    assert "ST_Intersects(analytics.report_versions.location, ST_MakeEnvelope(" in sql
    assert "ORDER BY analytics.report_versions.id, analytics.report_versions.version DESC" in sql


def test_state_query_without_bbox_has_no_spatial_filter() -> None:
    assert "ST_Intersects" not in _sql(states_query("district-douala-01", NOW, None))


def test_first_versions_query_filters_the_period_after_picking_the_oldest_version() -> None:
    sql = _sql(first_versions_query("district-douala-01", T1, NOW, NOW))
    inner, outer = sql.split(") AS first_versions")
    assert "SELECT DISTINCT ON (analytics.report_versions.id)" in inner
    inner_where = inner.split("FROM analytics.report_versions", 1)[1]
    assert "analytics.report_versions.tenant_id = " in inner_where
    assert "analytics.report_versions.updated_at <= " in inner_where
    assert "ORDER BY analytics.report_versions.id, analytics.report_versions.version ASC" in inner
    assert "observed_at" not in inner_where  # the period is applied only after the pick
    assert "first_versions.observed_at >= " in outer
    assert "first_versions.observed_at < " in outer
