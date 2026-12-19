"""Driver for the "Try the tenant guard" page.

The page loads the real guard (shared/tenancy/python/dwms_tenancy) and the real lab
(tests/tenant-isolation) into Pyodide, then calls the two functions below. Nothing
here re-implements the guard: every answer comes from the same code the CI suite runs.
"""

from __future__ import annotations

import asyncio
import json

from dwms_tenancy import TokenVerifier
from harness import request
from lab.gateway import LabGateway
from lab.mock_issuer import AUDIENCE, ISSUER, MockIssuer, forged_token_other_key
from lab.mock_tenants import TENANT_A, TENANT_B, TENANT_SUSPENDED, MockTenantDirectory
from lab.reports_service import REPORTS, ReportsService, build_app

ISSUER_ = MockIssuer()
VERIFIER = TokenVerifier.from_jwks(ISSUER_.jwks(), issuer=ISSUER, audience=AUDIENCE)


class _RegistryDown:
    def status(self, tenant_id):
        raise TimeoutError("tenant registry did not answer")


def _token(caller: str) -> str | None:
    tok = ISSUER_.token
    return {
        "citizen-a": lambda: tok(sub="citizen-a", role="citizen", tenant_id=TENANT_A),
        "citizen-b": lambda: tok(sub="citizen-b", role="citizen", tenant_id=TENANT_B),
        "admin": lambda: tok(sub="root", role="admin", tenant_id=TENANT_A),
        "suspended": lambda: tok(sub="citizen-s", role="citizen", tenant_id=TENANT_SUSPENDED),
        "expired": lambda: tok(sub="citizen-a", role="citizen", tenant_id=TENANT_A, ttl_seconds=-120),
        "forged": lambda: forged_token_other_key(sub="citizen-a", role="citizen", tenant_id=TENANT_A),
        "none": lambda: None,
    }[caller]()


def _explain(status: int, body, route: str, spoof: list[str]) -> str:
    code = body.get("error", {}).get("code") if isinstance(body, dict) else None
    if code == "unauthorized":
        return "401: the token is missing, expired or not signed by the gateway's key, so the request is refused before any data is touched."
    if code == "tenant_mismatch":
        return "403 (rule G3): an X-Tenant-Id copy disagrees with the token. The service checks every copy, because a request can bypass the gateway."
    if code == "tenant_suspended":
        return "403: the caller's district is suspended in the tenant registry."
    if code == "tenancy_unavailable":
        return "503: the tenant registry did not answer, so the guard refuses the request instead of letting it through (fail closed)."
    if code == "not_found":
        return "404 (rule G7): the report does not exist or belongs to another district. Both answers are identical, so nothing leaks."
    if status in (200, 201, 204):
        note = "Allowed. The answer only contains the caller's district's data (rule G4)."
        if spoof and route == "gateway":
            note += " The spoofed X-Tenant-Id was removed by the gateway (rule G1), so it had no effect."
        if isinstance(body, dict) and "items" in body and len({i["tenant_id"] for i in body["items"]}) > 1:
            note = "Allowed for admin: the only role that may see every district (rule G5)."
        return note
    return f"HTTP {status}."


async def send(caller: str, route: str, action: str, spoof: list[str], registry_up: bool) -> str:
    service = ReportsService()
    a_report = service.seed(TENANT_A, "akwa", 40).id
    b_report = service.seed(TENANT_B, "akwa", 90).id
    directory = MockTenantDirectory() if registry_up else _RegistryDown()
    app = build_app(service, verifier=VERIFIER, directory=directory)
    if route == "gateway":
        app = LabGateway(app, verifier=VERIFIER)
    method, path, body, query = {
        "list": ("GET", REPORTS, None, "area=akwa"),
        "get-a": ("GET", f"{REPORTS}/{a_report}", None, ""),
        "get-b": ("GET", f"{REPORTS}/{b_report}", None, ""),
        "get-missing": ("GET", f"{REPORTS}/r-does-not-exist", None, ""),
        "patch-b": ("PATCH", f"{REPORTS}/{b_report}", {"fill_pct": 0}, ""),
        "delete-b": ("DELETE", f"{REPORTS}/{b_report}", None, ""),
        "create": ("POST", REPORTS, {"area": "akwa", "fill_pct": 55, "tenant_id": TENANT_B}, ""),
    }[action]
    headers = [("X-Tenant-Id", value) for value in spoof]
    tok = _token(caller)
    resp = await request(app, method, path, token=tok, headers=headers, body=body, query=query)
    b_after = service.reports.get(b_report)
    sent = [f"{method} {path}{'?' + query if query else ''}"]
    sent.append("Authorization: " + ("Bearer " + tok[:24] + "..." if tok else "(none)"))
    sent += [f"X-Tenant-Id: {v}" for v in spoof]
    if body is not None:
        sent += ["", json.dumps(body)]
    return json.dumps({
        "request": "\n".join(sent),
        "status": resp.status,
        "headers": {k: v for k, v in resp.headers.items() if k in ("x-request-id", "cache-control", "www-authenticate", "retry-after", "x-cache")},
        "body": resp.body,
        "explain": _explain(resp.status, resp.body, route, spoof),
        "b_report_after": b_after.public() if b_after else None,
    })


async def run_suite_async() -> str:
    import test_isolation_e2e as suite

    out = []
    for case_id, (case, routes) in suite.CASES.items():
        for route in routes:
            problems = await case(suite.make_env(route))
            out.append({"kind": "case", "case": case_id, "route": route, "ok": problems == [],
                        "detail": (case.__doc__ or "").strip().split("\n")[0], "problems": problems})
    for case_id, faults in suite.LEAKS:
        fault = next(k for k, v in vars(faults).items() if v)
        for route in suite.ROUTES:
            case, _ = suite.CASES[case_id]
            problems = await case(suite.make_env(route, faults))
            out.append({"kind": "leak", "case": case_id, "route": route, "ok": problems != [],
                        "detail": f"bug switched on: {fault}", "problems": problems[:1]})
    return json.dumps(out)
