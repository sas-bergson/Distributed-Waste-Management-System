"""Feature 20: POST /reports with an Idempotency-Key (fast tests on the in-memory repository).

The race-condition and crash-safety guarantees are proven against a real PostGIS in
test_idempotency_postgres.py; these tests pin the HTTP contract.
"""

import uuid
from datetime import timedelta
from typing import Any

import httpx
import pytest

from tests.conftest import TenantToken, bearer
from tests.fakes import InMemoryReportRepository
from tests.test_reports import report_body

pytestmark = pytest.mark.anyio

KEY = "3f1c2a52-6a52-4f5e-9d44-5f7f1f0f9a10"


async def post(
    client: httpx.AsyncClient, token: str, key: str | None = KEY, **overrides: Any
) -> httpx.Response:
    headers = bearer(token)
    if key is not None:
        headers["Idempotency-Key"] = key
    return await client.post("/reports", json=report_body(**overrides), headers=headers)


async def test_first_request_creates_and_is_not_marked_replayed(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    response = await post(client, make_token())
    assert response.status_code == 201
    assert "idempotency-replayed" not in response.headers
    assert len(repo.rows) == 1


async def test_retry_replays_the_same_report_and_creates_nothing(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    first = await post(client, token)
    retry = await post(client, token)

    assert retry.status_code == 201
    assert retry.headers["idempotency-replayed"] == "true"
    assert retry.json() == first.json()
    assert retry.headers["location"] == first.headers["location"]
    assert retry.headers["etag"] == first.headers["etag"]
    assert len(repo.rows) == 1


async def test_a_hundred_retries_still_one_report(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    ids = {(await post(client, token)).json()["id"] for _ in range(100)}
    assert len(ids) == 1
    assert len(repo.rows) == 1


async def test_same_key_different_body_is_refused_not_replayed(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    await post(client, token)
    clash = await post(client, token, amount_bucket="overflow")

    assert clash.status_code == 422
    assert clash.headers["content-type"] == "application/problem+json"
    assert clash.json()["type"].endswith("/idempotency-key-reuse")
    assert len(repo.rows) == 1  # and the old answer was not served for the new request


async def test_equivalent_bodies_match_despite_serialisation_differences(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    headers = {**bearer(token), "Idempotency-Key": KEY, "Content-Type": "application/json"}
    # Different key order, extra whitespace, 4.0511 written 4.05110, explicit nulls
    a = '{"latitude":4.0511,"longitude":9.7679,"amount_bucket":"high","waste_type":"household"}'
    b = (
        '{ "waste_type": "household", "description": null, "accuracy_m": null, '
        '"amount_bucket": "high", "longitude": 9.76790, "latitude": 4.05110 }'
    )
    first = await client.post("/reports", content=a, headers=headers)
    second = await client.post("/reports", content=b, headers=headers)
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.headers["idempotency-replayed"] == "true"
    assert len(repo.rows) == 1


async def test_keys_are_private_to_each_reporter(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    alice = await post(client, make_token(sub="alice"))
    bob = await post(client, make_token(sub="bob"))  # same key string, different user

    assert alice.status_code == bob.status_code == 201
    assert "idempotency-replayed" not in bob.headers
    assert alice.json()["id"] != bob.json()["id"]
    assert len(repo.rows) == 2


async def test_keys_are_private_to_each_district(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    a = await post(client, make_token(sub="same-user", tenant_id="district-a"))
    b = await post(client, make_token(sub="same-user", tenant_id="district-b"))
    assert a.json()["id"] != b.json()["id"]
    assert b.json()["tenant_id"] == "district-b"  # never the other district's report


async def test_a_different_key_is_a_different_report(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    await post(client, token, key="key-one")
    await post(client, token, key="key-two")
    assert len(repo.rows) == 2


async def test_no_key_keeps_the_old_behaviour(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    await post(client, token, key=None)
    await post(client, token, key=None)
    assert len(repo.rows) == 2
    assert not repo.keys


async def test_an_expired_key_can_be_reused(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    first = await post(client, token)
    repo.clock_skew = timedelta(days=2)  # default TTL is 24 h
    later = await post(client, token, amount_bucket="low")  # even with a different body

    assert later.status_code == 201
    assert "idempotency-replayed" not in later.headers
    assert later.json()["id"] != first.json()["id"]


async def test_purge_removes_only_expired_keys(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    await post(client, token, key="old")
    repo.clock_skew = timedelta(hours=23)
    await post(client, token, key="fresh")
    repo.clock_skew = timedelta(hours=25)  # "old" is 25 h old, "fresh" 2 h
    assert repo.purge_expired_idempotency_keys() == 1
    assert {slot[2] for slot in repo.keys} == {"fresh"}


async def test_concurrent_first_attempt_answers_409_with_retry_after(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    repo.first_attempt_running = True
    response = await post(client, make_token())
    assert response.status_code == 409
    assert response.headers["retry-after"] == "1"
    assert response.json()["type"].endswith("/idempotency-in-progress")


@pytest.mark.parametrize(
    "bad_key",
    ["", " ", "has space", "tab\there", "é-accent", "x" * 129, "line\nbreak"],
)
async def test_malformed_keys_are_rejected_before_any_work(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository, bad_key: str
) -> None:
    response = await client.post(
        "/reports",
        json=report_body(),
        # bytes: httpx refuses non-ASCII str header values
        headers={**bearer(make_token()), "Idempotency-Key": bad_key.encode()},
    )
    assert response.status_code in (400, 422)  # h11/httpx may refuse control chars first
    assert not repo.rows


async def test_the_longest_valid_key_works(
    client: httpx.AsyncClient, make_token: TenantToken
) -> None:
    assert (await post(client, make_token(), key="k" * 128)).status_code == 201


async def test_repeated_key_header_is_rejected(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    response = await client.post(
        "/reports",
        json=report_body(),
        headers=[  # type: ignore[arg-type]
            ("Authorization", f"Bearer {make_token()}"),
            ("Idempotency-Key", "one"),
            ("Idempotency-Key", "two"),
        ],
    )
    assert response.status_code == 400
    assert response.json()["type"].endswith("/invalid-idempotency-key")
    assert not repo.rows


async def test_invalid_body_with_a_key_does_not_consume_the_key(
    client: httpx.AsyncClient, make_token: TenantToken, repo: InMemoryReportRepository
) -> None:
    token = make_token()
    bad = await post(client, token, latitude=999)  # fails validation
    assert bad.status_code == 422
    good = await post(client, token)  # same key, now a valid body
    assert good.status_code == 201
    assert "idempotency-replayed" not in good.headers


async def test_unauthenticated_request_never_touches_the_store(
    client: httpx.AsyncClient, repo: InMemoryReportRepository
) -> None:
    response = await client.post("/reports", json=report_body(), headers={"Idempotency-Key": KEY})
    assert response.status_code == 401
    assert not repo.keys


async def test_key_is_required_when_the_deployment_says_so(
    client: httpx.AsyncClient,
    make_token: TenantToken,
    repo: InMemoryReportRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import get_settings

    monkeypatch.setenv("IDEMPOTENCY_REQUIRED", "true")
    get_settings.cache_clear()
    try:
        missing = await post(client, make_token(), key=None)
        assert missing.status_code == 428
        assert missing.json()["type"].endswith("/idempotency-key-required")
        assert (await post(client, make_token(), key=str(uuid.uuid4()))).status_code == 201
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
