"""Feature 18 (Waste report API) contract tests, Objective 1.

Written from the contract `docs/api/locations.yaml` (#95) and the scenarios in the
Feature 18 design document §12, not from the implementation.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

VALID = {
    "latitude": 4.0511,
    "longitude": 9.7679,
    "amount_bucket": "high",
    "waste_type": "household",
}


def submit(api, headers, **changes):
    return api.post("/reports", json={**VALID, **changes}, headers=headers)


def error_fields(response):
    return [e["field"] for e in response.json()["errors"]]


# ---------- health ----------


def test_health_needs_no_token(api):
    r = api.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ---------- §12.1 positive scenarios ----------


def test_valid_report_is_created(api, token):
    me = str(uuid.uuid4())
    r = submit(api, token(sub=me))
    assert r.status_code == 201
    body = r.json()
    assert r.headers["location"] == f"/reports/{body['id']}"
    assert r.headers["etag"] == '"1"'
    assert body["status"] == "open"
    assert body["version"] == 1
    assert body["reporter"] == {"id": me, "role": "field_agent"}  # from the token, not the body
    assert (body["latitude"], body["longitude"]) == (VALID["latitude"], VALID["longitude"])


def test_created_report_can_be_read_back(api, token):
    created = submit(api, token()).json()
    r = api.get(f"/reports/{created['id']}", headers=token())
    assert r.status_code == 200
    assert r.json()["id"] == created["id"]
    assert r.headers["etag"] == '"1"'


def test_created_report_appears_in_its_map_area(api, token, district):
    created = submit(api, token(), latitude=4.05, longitude=9.70).json()
    inside = api.get("/reports", params={"bbox": "4.0,9.6,4.1,9.8"}, headers=token()).json()
    outside = api.get("/reports", params={"bbox": "3.8,11.4,3.9,11.6"}, headers=token()).json()
    assert created["id"] in [i["id"] for i in inside["items"]]
    assert created["id"] not in [i["id"] for i in outside["items"]]


def test_offline_report_keeps_when_the_waste_was_seen(api, token):
    seen = (datetime.now(UTC) - timedelta(hours=3)).replace(microsecond=0)
    r = submit(api, token(), observed_at=seen.isoformat(), location_source="manual_pin")
    assert r.status_code == 201
    assert datetime.fromisoformat(r.json()["observed_at"]) == seen


# ---------- §12.2 negative scenarios ----------


def test_missing_required_fields_are_listed(api, token):
    r = api.post("/reports", json={}, headers=token())
    assert r.status_code == 422
    assert r.headers["content-type"] == "application/problem+json"
    assert {"latitude", "longitude", "amount_bucket", "waste_type"} <= set(error_fields(r))


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"latitude": 95}, "latitude"),
        ({"longitude": 181}, "longitude"),
        ({"waste_type": "spaceship"}, "waste_type"),
        ({"amount_bucket": "huge"}, "amount_bucket"),
        ({"observed_at": "yesterday"}, "observed_at"),
    ],
    ids=["latitude", "longitude", "waste-type", "amount", "timestamp-format"],
)
def test_invalid_values_are_rejected(api, token, changes, field):
    r = submit(api, token(), **changes)
    assert r.status_code == 422
    assert field in error_fields(r)


def test_future_timestamp_is_rejected(api, token):
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    r = submit(api, token(), observed_at=tomorrow)
    assert r.status_code == 422


def test_malformed_json_is_rejected(api, token):
    r = api.post(
        "/reports", content=b"{oops", headers={**token(), "Content-Type": "application/json"}
    )
    assert r.status_code == 422
    assert error_fields(r) == ["body"]


def test_reporter_cannot_be_chosen_in_the_body(api, token):
    r = submit(api, token(), reporter_id="someone-else")
    assert r.status_code == 422


# ---------- security ----------


def test_request_without_token_is_401(api):
    r = api.post("/reports", json=VALID)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_request_with_a_fake_token_is_401(api):
    r = api.get("/reports", headers={"Authorization": "Bearer not.a.token"})
    assert r.status_code == 401


def test_other_district_cannot_see_the_report(api, token):
    created = submit(api, token()).json()
    r = api.get(f"/reports/{created['id']}", headers=token(tenant=f"other-{uuid.uuid4().hex[:6]}"))
    assert r.status_code == 404


def test_citizen_cannot_change_the_status(api, token):
    me = str(uuid.uuid4())
    created = submit(api, token(role="citizen", sub=me)).json()
    r = api.patch(
        f"/reports/{created['id']}",
        json={"status": "collected"},
        headers={**token(role="citizen", sub=me), "If-Match": '"1"'},
    )
    assert r.status_code == 403


# ---------- updates and concurrency ----------


def test_update_with_the_current_version_succeeds(api, token):
    created = submit(api, token()).json()
    r = api.patch(
        f"/reports/{created['id']}",
        json={"amount_bucket": "overflow"},
        headers={**token(), "If-Match": '"1"'},
    )
    assert r.status_code == 200
    assert r.json()["version"] == 2
    assert r.headers["etag"] == '"2"'


def test_update_with_an_old_version_is_refused(api, token):
    created = submit(api, token()).json()
    first = api.patch(
        f"/reports/{created['id']}",
        json={"amount_bucket": "overflow"},
        headers={**token(), "If-Match": '"1"'},
    )
    second = api.patch(
        f"/reports/{created['id']}",
        json={"amount_bucket": "empty"},
        headers={**token(), "If-Match": '"1"'},
    )
    assert first.status_code == 200
    assert second.status_code == 412  # no lost update
    assert (
        api.get(f"/reports/{created['id']}", headers=token()).json()["amount_bucket"] == "overflow"
    )


def test_update_without_if_match_is_428(api, token):
    created = submit(api, token()).json()
    r = api.patch(f"/reports/{created['id']}", json={"amount_bucket": "low"}, headers=token())
    assert r.status_code == 428


# ---------- re-check (observed_at on PATCH) ----------


def test_recheck_moves_observed_at_forward(api, token):
    seen = (datetime.now(UTC) - timedelta(hours=5)).replace(microsecond=0)
    created = submit(api, token(), observed_at=seen.isoformat()).json()
    rechecked = datetime.now(UTC).replace(microsecond=0)
    r = api.patch(
        f"/reports/{created['id']}",
        json={"observed_at": rechecked.isoformat()},
        headers={**token(), "If-Match": '"1"'},
    )
    assert r.status_code == 200
    assert datetime.fromisoformat(r.json()["observed_at"]) == rechecked


@pytest.mark.parametrize(
    "when",
    [timedelta(days=1), timedelta(hours=-10)],
    ids=["in-the-future", "earlier-than-current"],
)
def test_recheck_with_a_bad_time_is_rejected(api, token, when):
    seen = datetime.now(UTC) - timedelta(hours=5)
    created = submit(api, token(), observed_at=seen.isoformat()).json()
    r = api.patch(
        f"/reports/{created['id']}",
        json={"observed_at": (datetime.now(UTC) + when).isoformat()},
        headers={**token(), "If-Match": '"1"'},
    )
    assert r.status_code == 422
    assert error_fields(r) == ["observed_at"]
