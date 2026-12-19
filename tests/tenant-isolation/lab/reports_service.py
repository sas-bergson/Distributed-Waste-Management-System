"""A small tenant-scoped service for the isolation suite (Feature 17).

The real resource services (Locations #95, Requests #178, Realtime #193) are not
merged yet, so the end-to-end isolation cases run against this stand-in. It is
written the way a real DWMS service should use the shared guard:

- `TenantGuardMiddleware` in front of everything;
- every query filtered by `tenant_scope(principal)` (G4, admin is the only exception, G5);
- another tenant's resource answers exactly like a missing one (G7);
- cache, idempotency and realtime keys built with `tenant_key` (G6).

`Faults` switches on one classic tenancy bug at a time. The suite runs every case
against the correct service, then against each faulty copy, to prove that each
case really detects the leak it is meant to catch (a test that cannot fail proves
nothing). The faults exist only in this lab.

Endpoints (paths follow the /v1/api convention):

    GET    /healthz                                  public
    GET    /v1/api/locations/reports?area=...        list (cached per tenant + area)
    POST   /v1/api/locations/reports                 create (Idempotency-Key optional)
    GET    /v1/api/locations/reports/{id}
    PATCH  /v1/api/locations/reports/{id}
    DELETE /v1/api/locations/reports/{id}
    WS     /v1/api/realtime/ws?tenant=<id>           report events of that tenant
"""

from __future__ import annotations

import itertools
import json
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs

from dwms_tenancy import (
    TenantDirectory,
    TenantGuardError,
    TenantGuardMiddleware,
    TokenVerifier,
    require_tenant,
    tenant_key,
    tenant_scope,
)

REPORTS = "/v1/api/locations/reports"
REALTIME = "/v1/api/realtime/ws"


@dataclass(frozen=True)
class Faults:
    """One flag per classic tenancy bug. All False = the correct service."""

    unscoped_get: bool = False        # T1: read by id without the tenant filter
    unscoped_list: bool = False       # T2: list without the tenant filter
    unscoped_write: bool = False      # T3: update/delete by id without the tenant filter
    reveal_other_tenant: bool = False  # T1/G7: 403 instead of 404, leaks that the id exists
    shared_cache_key: bool = False    # T7: cache key without the tenant
    shared_idempotency_key: bool = False  # T8: idempotency key without the tenant
    open_channels: bool = False       # T9: subscribe to any tenant's channel


@dataclass
class Report:
    id: str
    tenant_id: str
    area: str
    fill_pct: int
    version: int = 1

    def public(self) -> dict[str, Any]:
        return {"id": self.id, "tenant_id": self.tenant_id, "area": self.area,
                "fill_pct": self.fill_pct, "version": self.version}


@dataclass
class ReportsService:
    faults: Faults = field(default_factory=Faults)
    reports: dict[str, Report] = field(default_factory=dict)
    cache: dict[str, Any] = field(default_factory=dict)
    idempotency: dict[str, dict[str, Any]] = field(default_factory=dict)
    channels: dict[str, list[Any]] = field(default_factory=dict)
    _ids: Any = field(default_factory=lambda: itertools.count(1))

    # --- data access: every read and write goes through the tenant scope (G4) ---

    def seed(self, tenant_id: str, area: str, fill_pct: int) -> Report:
        report = Report(id=f"r-{next(self._ids)}", tenant_id=tenant_id, area=area, fill_pct=fill_pct)
        self.reports[report.id] = report
        return report

    def _visible(self, report: Report | None, scope: str | None, unscoped: bool) -> Report | None:
        if report is None:
            return None
        if unscoped or scope is None or report.tenant_id == scope:
            return report
        return None

    def find(self, report_id: str, scope: str | None, *, write: bool = False) -> Report | None:
        unscoped = self.faults.unscoped_write if write else self.faults.unscoped_get
        return self._visible(self.reports.get(report_id), scope, unscoped)

    def list(self, scope: str | None, area: str | None) -> list[Report]:
        rows = [r for r in self.reports.values() if area is None or r.area == area]
        if not self.faults.unscoped_list:
            rows = [r for r in rows if scope is None or r.tenant_id == scope]
        return sorted(rows, key=lambda r: r.id)

    # --- tenant-scoped shared state (G6) ---

    def cache_key(self, tenant: str, area: str) -> str:
        return f"reports:{area}" if self.faults.shared_cache_key else tenant_key(tenant, "reports", area)

    def idem_key(self, tenant: str, sub: str, key: str) -> str:
        return f"idem:{key}" if self.faults.shared_idempotency_key else tenant_key(tenant, "idem", sub, key)

    def channel(self, tenant: str) -> str:
        return tenant_key(tenant, "reports")

    async def publish(self, tenant: str, event: dict[str, Any]) -> None:
        for send in list(self.channels.get(self.channel(tenant), [])):
            await send({"type": "websocket.send", "text": json.dumps(event)})


def build_app(
    service: ReportsService, *, verifier: TokenVerifier, directory: TenantDirectory
) -> TenantGuardMiddleware:
    """The service as deployed: the guard in front of the handlers."""
    return TenantGuardMiddleware(_Handlers(service), verifier=verifier, directory=directory,
                                 public_paths=("/healthz",))


class _Handlers:
    def __init__(self, service: ReportsService) -> None:
        self.s = service

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "websocket":
            await self._websocket(scope, receive, send)
            return
        path, method = scope["path"], scope["method"]
        request_id = scope.get("state", {}).get("request_id", "-")
        if path == "/healthz":
            await _json(send, 200, {"status": "ok"}, request_id)
            return
        principal = scope["state"]["principal"]
        tenant = principal.tenant_id
        scope_tenant = None if principal.is_admin else tenant
        body = await _read_json(receive)
        try:
            if path == REPORTS and method == "GET":
                area = parse_qs(scope.get("query_string", b"").decode()).get("area", [None])[0]
                await self._list(send, scope_tenant, tenant, area, request_id)
            elif path == REPORTS and method == "POST":
                await self._create(send, scope, principal, tenant, body, request_id)
            elif path.startswith(REPORTS + "/"):
                await self._one(send, method, path.rsplit("/", 1)[1], scope_tenant, tenant, body, request_id)
            else:
                await _json(send, 404, _error("not_found", "Resource not found.", request_id), request_id)
        except TenantGuardError as err:
            await _json(send, err.status, err.envelope(request_id), request_id)

    async def _list(self, send, scope_tenant, tenant, area, request_id) -> None:
        if area is not None and scope_tenant is not None:
            key = self.s.cache_key(tenant, area)
            if key in self.s.cache:
                await _json(send, 200, self.s.cache[key], request_id, cache="HIT")
                return
            items = {"items": [r.public() for r in self.s.list(scope_tenant, area)]}
            self.s.cache[key] = items
            await _json(send, 200, items, request_id, cache="MISS")
            return
        items = {"items": [r.public() for r in self.s.list(scope_tenant, area)]}
        await _json(send, 200, items, request_id)

    async def _create(self, send, scope, principal, tenant, body, request_id) -> None:
        idem = _header(scope, b"idempotency-key")
        if idem:
            key = self.s.idem_key(tenant, principal.sub, idem)
            if key in self.s.idempotency:
                await _json(send, 201, self.s.idempotency[key], request_id)
                return
        # Any tenant_id in the body is ignored: the tenant comes from the token (G1/G2).
        report = self.s.seed(tenant, str(body.get("area", "unknown")), int(body.get("fill_pct", 0)))
        self.s.cache.clear()  # simple invalidation; the lab favours correctness over speed
        if idem:
            self.s.idempotency[key] = report.public()
        await self.s.publish(tenant, {"event": "report.created", "report": report.public()})
        await _json(send, 201, report.public(), request_id)

    async def _one(self, send, method, report_id, scope_tenant, tenant, body, request_id) -> None:
        write = method in ("PATCH", "DELETE")
        report = self.s.find(report_id, scope_tenant, write=write)
        if report is None:
            exists = report_id in self.s.reports
            if self.s.faults.reveal_other_tenant and exists:
                raise TenantGuardError(403, "tenant_forbidden", "You do not have access to this tenant.")
            await _json(send, 404, _error("not_found", "Resource not found.", request_id), request_id)
            return
        if method == "GET":
            await _json(send, 200, report.public(), request_id)
        elif method == "PATCH":
            report.fill_pct = int(body.get("fill_pct", report.fill_pct))
            report.version += 1
            await _json(send, 200, report.public(), request_id)
        elif method == "DELETE":
            del self.s.reports[report.id]
            await _json(send, 204, None, request_id)
        else:
            await _json(send, 405, _error("method_not_allowed", "Method not allowed.", request_id), request_id)

    async def _websocket(self, scope, receive, send) -> None:
        principal = scope["state"]["principal"]
        wanted = parse_qs(scope.get("query_string", b"").decode()).get("tenant", [principal.tenant_id])[0]
        if not self.s.faults.open_channels:
            try:
                require_tenant(principal, wanted)  # T9: own tenant only (admin may name any)
            except TenantGuardError:
                await receive()  # websocket.connect
                await send({"type": "websocket.close", "code": 4403})
                return
        await receive()  # websocket.connect
        await send({"type": "websocket.accept"})
        channel = self.s.channel(wanted)
        self.s.channels.setdefault(channel, []).append(send)
        try:
            while (await receive())["type"] != "websocket.disconnect":
                pass
        finally:
            self.s.channels[channel].remove(send)


def _header(scope, name: bytes) -> str | None:
    for k, v in scope.get("headers", []):
        if k.lower() == name:
            return v.decode("latin-1")
    return None


async def _read_json(receive) -> dict[str, Any]:
    chunks = []
    while True:
        message = await receive()
        chunks.append(message.get("body", b""))
        if not message.get("more_body"):
            break
    raw = b"".join(chunks)
    return json.loads(raw) if raw else {}


def _error(code: str, message: str, request_id: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "request_id": request_id}}


async def _json(send, status: int, payload: Any, request_id: str, cache: str | None = None) -> None:
    body = b"" if payload is None else json.dumps(payload).encode()
    headers = [(b"content-type", b"application/json"), (b"x-request-id", request_id.encode()),
               (b"cache-control", b"private, no-store")]
    if cache:
        headers.append((b"x-cache", cache.encode()))
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})
