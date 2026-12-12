"""The guard as ASGI middleware: refused requests never reach the app."""

import asyncio
import json

from dwms_tenancy import TenantGuardMiddleware
from lab.mock_tenants import TENANT_A, TENANT_B


class RecordingApp:
    """A downstream service that records whether it ran and who it saw."""

    def __init__(self):
        self.calls = []

    async def __call__(self, scope, receive, send):
        principal = scope.get("state", {}).get("principal")
        self.calls.append(principal)
        body = json.dumps({"tenant": principal.tenant_id if principal else None}).encode()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": body})


def call(app, path="/v1/api/locations/reports", headers=None, scope_type="http"):
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    scope = {"type": scope_type, "path": path, "headers": raw}
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    return sent


def guarded(verifier, directory):
    inner = RecordingApp()
    return inner, TenantGuardMiddleware(inner, verifier=verifier, directory=directory)


def response(sent):
    start = next(m for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return start["status"], dict(start["headers"]), json.loads(body)


def test_valid_request_reaches_the_app_with_the_verified_principal(issuer, verifier, directory):
    inner, app = guarded(verifier, directory)
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A)
    status, _, body = response(call(app, headers={"Authorization": f"Bearer {token}"}))
    assert status == 200 and body == {"tenant": TENANT_A}
    assert inner.calls[0].tenant_id == TENANT_A


def test_t6_unauthenticated_request_never_reaches_the_app(verifier, directory):
    inner, app = guarded(verifier, directory)
    status, headers, body = response(call(app, headers={"X-Request-Id": "req-42"}))
    assert status == 401 and inner.calls == []
    assert body == {"error": {"code": "unauthorized", "message": "A valid access token is required.",
                              "request_id": "req-42"}}
    assert headers[b"www-authenticate"] == b"Bearer"
    assert headers[b"cache-control"] == b"no-store"


def test_t5_spoofed_tenant_header_never_reaches_the_app(issuer, verifier, directory):
    inner, app = guarded(verifier, directory)
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A)
    status, _, body = response(call(app, headers={"Authorization": f"Bearer {token}", "X-Tenant-Id": TENANT_B}))
    assert status == 403 and body["error"]["code"] == "tenant_mismatch"
    assert inner.calls == []


def test_error_always_carries_a_request_id(verifier, directory):
    _, app = guarded(verifier, directory)
    status, headers, body = response(call(app))
    assert status == 401 and body["error"]["request_id"]
    assert headers[b"x-request-id"].decode() == body["error"]["request_id"]


def test_healthz_stays_public(verifier, directory):
    inner, app = guarded(verifier, directory)
    status, _, _ = response(call(app, path="/healthz"))
    assert status == 200 and inner.calls == [None]


def test_t9_websocket_without_token_is_closed_before_the_app(verifier, directory):
    inner, app = guarded(verifier, directory)
    sent = call(app, path="/v1/api/realtime/ws", scope_type="websocket")
    assert sent == [{"type": "websocket.close", "code": 4401}]
    assert inner.calls == []
