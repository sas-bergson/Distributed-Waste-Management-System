"""ASGI middleware that applies the tenant guard to every HTTP and WebSocket request.

Works with any ASGI app (FastAPI, Starlette). It does not trust anything upstream:
a request may reach the service directly, bypassing the gateway, so the middleware
enforces the identity rules itself.

- Every request, public or not, has its client-sent `X-Tenant-Id` / `X-User-Id`
  removed before the app sees it (G1 as defence in depth).
- On a protected path the token is verified and every copy of `X-Tenant-Id` must
  equal the token's tenant (G3). The app then receives exactly one `X-Tenant-Id`
  and one `X-User-Id`, set from the verified token, and the `Principal` in
  `scope["state"]["principal"]`. Handlers read the caller from there, never from
  client headers.
- On a public path no principal is set, so a public handler cannot serve
  tenant-scoped data by accident: it has no tenant to filter by.
- A refused request is answered here with the DWMS error envelope and never reaches
  the app, so nothing downstream (caches, idempotency replay) runs for it.

    app = TenantGuardMiddleware(app, verifier=verifier, directory=directory)
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from .guard import TenantDirectory, TenantGuardError, TokenVerifier, authenticate
from .ids import new_ulid

Scope = dict[str, Any]
Receive = Callable[[], Awaitable[dict[str, Any]]]
Send = Callable[[dict[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

IDENTITY_HEADERS = (b"x-tenant-id", b"x-user-id")


def _header_values(scope: Scope, name: bytes) -> list[str]:
    """Every value of a header, in order (HTTP allows a header to appear more than once)."""
    return [value.decode("latin-1") for key, value in scope.get("headers", []) if key.lower() == name]


def _single(scope: Scope, name: bytes) -> str | None:
    values = _header_values(scope, name)
    return values[0] if len(values) == 1 else None


def _with_headers(scope: Scope, extra: list[tuple[bytes, bytes]]) -> Scope:
    """A copy of the scope with client identity headers removed and `extra` appended."""
    kept = [(k, v) for k, v in scope.get("headers", []) if k.lower() not in IDENTITY_HEADERS]
    return {**scope, "headers": kept + extra}


class TenantGuardMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        verifier: TokenVerifier,
        directory: TenantDirectory,
        public_paths: Iterable[str] = ("/healthz",),
    ) -> None:
        self._app = app
        self._verifier = verifier
        self._directory = directory
        self._public = frozenset(public_paths)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self._app(scope, receive, send)
            return
        # A duplicated X-Request-Id is ignored rather than trusted.
        request_id = _single(scope, b"x-request-id") or new_ulid()
        if scope.get("path") in self._public:
            # Public: no authentication, but client identity headers never pass.
            await self._app(_with_headers(scope, []), receive, send)
            return
        authorization = _header_values(scope, b"authorization")
        try:
            principal = authenticate(
                authorization=authorization[0] if len(authorization) == 1 else None,
                tenant_header=_header_values(scope, b"x-tenant-id"),
                verifier=self._verifier,
                directory=self._directory,
            )
        except TenantGuardError as err:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": _close_code(err.status)})
                return
            await _send_error(send, err, request_id)
            return
        trusted = _with_headers(
            scope,
            [
                (b"x-tenant-id", principal.tenant_id.encode("latin-1")),
                (b"x-user-id", principal.sub.encode("latin-1")),
            ],
        )
        trusted["state"] = {**scope.get("state", {}), "principal": principal, "request_id": request_id}
        await self._app(trusted, receive, send)


def _close_code(status: int) -> int:
    # WebSocket close codes 4000-4999 are free for applications; mirror the HTTP status.
    return {401: 4401, 403: 4403, 503: 4503}.get(status, 4403)


async def _send_error(send: Send, err: TenantGuardError, request_id: str) -> None:
    body = json.dumps(err.envelope(request_id)).encode()
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode()),
        (b"x-request-id", request_id.encode()),
        (b"cache-control", b"no-store"),
    ]
    if err.status == 401:
        headers.append((b"www-authenticate", b"Bearer"))
    if err.status == 503:
        headers.append((b"retry-after", b"5"))
    await send({"type": "http.response.start", "status": err.status, "headers": headers})
    await send({"type": "http.response.body", "body": body})
