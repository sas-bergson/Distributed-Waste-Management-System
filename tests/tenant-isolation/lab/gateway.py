"""Gateway hop for the isolation suite (rules G1 and G2).

The real gateway (Feature 12) is a Fastify service that will call
`registerTenantGuard` from shared/tenancy/ts. It is not merged yet (its first PR,
#98, was closed), so the suite puts this hop in front of the service. It performs the same three steps as
`guardRequest` in shared/tenancy/ts/src/tenant-headers.ts, in the same order:

1. strip every client-sent X-Tenant-Id / X-User-Id, on every path (G1);
2. on protected paths, verify the access token (401 with the DWMS envelope if not);
3. inject X-Tenant-Id / X-User-Id from the verified claims and an X-Request-Id
   (ULID when absent) (G2), then forward to the service.

The TypeScript module itself is covered by shared/tenancy/ts/test. When the
Feature 12 gateway lands, the `through_gateway` fixture of the suite points at the real gateway instead of
this hop; the cases do not change.
"""

from __future__ import annotations

import json

from dwms_tenancy import TenantGuardError, TokenVerifier, bearer_token, new_ulid

IDENTITY = (b"x-tenant-id", b"x-user-id")


class LabGateway:
    def __init__(self, upstream, *, verifier: TokenVerifier, public_paths=("/healthz",)) -> None:
        self._upstream = upstream
        self._verifier = verifier
        self._public = frozenset(public_paths)

    async def __call__(self, scope, receive, send) -> None:
        headers = [(k, v) for k, v in scope.get("headers", []) if k.lower() not in IDENTITY]  # G1
        existing = [v for k, v in headers if k.lower() == b"x-request-id"]
        request_id = existing[0].decode() if len(existing) == 1 and existing[0].strip() else new_ulid()
        headers = [(k, v) for k, v in headers if k.lower() != b"x-request-id"]
        headers.append((b"x-request-id", request_id.encode()))
        if scope.get("path") not in self._public:
            auth = [v.decode() for k, v in headers if k.lower() == b"authorization"]
            try:
                principal = self._verifier.verify(bearer_token(auth[0] if len(auth) == 1 else None))
            except TenantGuardError as err:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 4401})
                    return
                body = json.dumps(err.envelope(request_id)).encode()
                await send({"type": "http.response.start", "status": err.status, "headers": [
                    (b"content-type", b"application/json"), (b"x-request-id", request_id.encode()),
                    (b"cache-control", b"no-store"), (b"www-authenticate", b"Bearer")]})
                await send({"type": "http.response.body", "body": body})
                return
            headers += [(b"x-tenant-id", principal.tenant_id.encode()),  # G2
                        (b"x-user-id", principal.sub.encode())]
        await self._upstream({**scope, "headers": headers}, receive, send)
