"""ASGI middleware that applies the tenant guard to every HTTP request.

Works with any ASGI app (FastAPI, Starlette). On success it stores the verified
`Principal` in `scope["state"]["principal"]`, so route handlers read the caller from
there and never from headers. On failure it answers with the DWMS error envelope
and never calls the app — so nothing downstream (including idempotency replay or
caches) can run for an unauthenticated or cross-tenant request.

    app = TenantGuardMiddleware(app, verifier=verifier, directory=directory)
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from .guard import TenantDirectory, TenantGuardError, TokenVerifier, authenticate

Scope = dict[str, Any]
Receive = Callable[[], Awaitable[dict[str, Any]]]
Send = Callable[[dict[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def _header(scope: Scope, name: bytes) -> str | None:
    for key, value in scope.get("headers", []):
        if key.lower() == name:
            return value.decode("latin-1")
    return None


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
        if scope["type"] not in ("http", "websocket") or scope.get("path") in self._public:
            await self._app(scope, receive, send)
            return
        request_id = _header(scope, b"x-request-id") or uuid.uuid4().hex
        try:
            principal = authenticate(
                authorization=_header(scope, b"authorization"),
                tenant_header=_header(scope, b"x-tenant-id"),
                verifier=self._verifier,
                directory=self._directory,
            )
        except TenantGuardError as err:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 4401 if err.status == 401 else 4403})
                return
            await _send_error(send, err, request_id)
            return
        scope.setdefault("state", {})["principal"] = principal
        await self._app(scope, receive, send)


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
    await send({"type": "http.response.start", "status": err.status, "headers": headers})
    await send({"type": "http.response.body", "body": body})
