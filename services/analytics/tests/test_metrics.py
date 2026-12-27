import re
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from app.main import create_app
from app.readmodel import MemoryReadModel
from lab.tokens import TokenSigner

SUMMARY = "/api/v1/analytics/volume/summary"
PERIOD = {"from": "2026-11-29T00:00:00Z", "to": "2026-12-06T12:00:00Z"}


@pytest.fixture
def app(read_model: MemoryReadModel, auth_key: None) -> FastAPI:
    return create_app(read_model=read_model)


@pytest.fixture
async def http(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    # raise_app_exceptions=False: an unexpected error comes back as a 500, as from uvicorn.
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://analytics") as c:
        yield c


def _value(text: str, name: str, **labels: str) -> float:
    # The value of one series in the Prometheus text format, 0 when it is absent.
    wanted = ",".join(f'{key}="{value}"' for key, value in sorted(labels.items()))
    for line in text.splitlines():
        match = re.fullmatch(rf"{name}\{{(.*)\}} (\S+)", line)
        if match and ",".join(sorted(match.group(1).split(","))) == wanted:
            return float(match.group(2))
    return 0.0


@pytest.mark.anyio
async def test_metrics_follow_the_feature_4_names_and_labels(
    http: httpx.AsyncClient, signer: TokenSigner
) -> None:
    token = {"Authorization": f"Bearer {signer.token('supervisor', 'district-douala-01')}"}
    assert (await http.get(SUMMARY, params=PERIOD, headers=token)).status_code == 200
    assert (await http.get(SUMMARY, params=PERIOD)).status_code == 401
    response = await http.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain; version=0.0.4")
    text = response.text
    route = "/api/v1/analytics/volume/summary"
    assert _value(text, "http_requests_total", method="GET", route=route, status="200") == 1
    assert _value(text, "http_requests_total", method="GET", route=route, status="401") == 1
    bucket = {"method": "GET", "route": route, "le": "+Inf"}
    assert _value(text, "http_request_duration_seconds_bucket", **bucket) == 2


@pytest.mark.anyio
async def test_labels_stay_bounded(http: httpx.AsyncClient, signer: TokenSigner) -> None:
    token = {"Authorization": f"Bearer {signer.token('supervisor', 'district-douala-01')}"}
    for path in ("/no-such-page", "/api/v1/analytics/volume/nothing-here"):
        assert (await http.get(path)).status_code == 404
    await http.get(SUMMARY, params={**PERIOD, "tenant_id": "district-douala-02"}, headers=token)
    for method in ("BREW", "PROPFIND"):
        await http.request(method, SUMMARY)
    text = (await http.get("/metrics")).text
    assert _value(text, "http_requests_total", method="other", route=SUMMARY, status="405") == 2
    assert "BREW" not in text and "PROPFIND" not in text
    # Unknown paths share one label; no raw path, tenant, token or request id gets in.
    assert _value(text, "http_requests_total", method="GET", route="unmatched", status="404") == 2
    for leaked in ("no-such-page", "nothing-here", "district-douala", "Bearer", "request_id"):
        assert leaked not in text
    # Scrapes are not counted, so /metrics itself never appears.
    assert 'route="/metrics"' not in text


@pytest.mark.anyio
async def test_an_unexpected_error_counts_as_500(
    app: FastAPI, http: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> bool:
        raise RuntimeError("boom")

    monkeypatch.setattr(app.state.read_model, "ping", broken)
    assert (await http.get("/healthz")).status_code == 500
    text = (await http.get("/metrics")).text
    assert _value(text, "http_requests_total", method="GET", route="/healthz", status="500") == 1


def test_each_app_counts_on_its_own() -> None:
    first, second = create_app(MemoryReadModel()), create_app(MemoryReadModel())
    assert first.state.metrics.registry is not second.state.metrics.registry
