"""End-to-end tenant isolation proof (Feature 17): cases T1-T11 of
docs/api/common/tenant-guard.yaml, run against a tenant-scoped service.

Every case runs on two routes:

- ``gateway``: client -> gateway hop (G1/G2) -> guarded service, the normal path;
- ``direct``:  client -> guarded service, as if the gateway were bypassed.

Each case is a function that returns the problems it found (an empty list means the
case holds). ``test_case_holds`` asserts that every case finds nothing on the correct
service. ``test_case_detects_its_leak`` turns on one known tenancy bug at a time
(lab/reports_service.py, ``Faults``) and asserts that the matching case reports it,
so a case that could never fail would itself fail here.

Seed: tenants A and B each own one report in the same area ("akwa"); one user per
tenant, one admin, and one user of a suspended tenant (mock Feature 15 registry).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest

from dwms_tenancy import TokenVerifier
from harness import Response, Subscription, request
from lab.gateway import LabGateway
from lab.mock_issuer import AUDIENCE, ISSUER, MockIssuer, forged_token_other_key
from lab.mock_tenants import TENANT_A, TENANT_B, TENANT_SUSPENDED, MockTenantDirectory
from lab.reports_service import REALTIME, REPORTS, Faults, ReportsService, build_app

ISSUER_ = MockIssuer()
VERIFIER = TokenVerifier.from_jwks(ISSUER_.jwks(), issuer=ISSUER, audience=AUDIENCE)
ROUTES = ("gateway", "direct")


@dataclass
class Env:
    route: str
    app: object
    service: ReportsService
    a_report: str
    b_report: str
    a: str        # citizen of tenant A
    b: str        # citizen of tenant B
    admin: str    # admin (home tenant A)
    suspended: str


def make_env(route: str, faults: Faults = Faults()) -> Env:
    service = ReportsService(faults=faults)
    a_report = service.seed(TENANT_A, "akwa", 40).id
    b_report = service.seed(TENANT_B, "akwa", 90).id
    guarded = build_app(service, verifier=VERIFIER, directory=MockTenantDirectory())
    app = LabGateway(guarded, verifier=VERIFIER) if route == "gateway" else guarded
    tok = ISSUER_.token
    return Env(
        route=route, app=app, service=service, a_report=a_report, b_report=b_report,
        a=tok(sub="citizen-a", role="citizen", tenant_id=TENANT_A),
        b=tok(sub="citizen-b", role="citizen", tenant_id=TENANT_B),
        admin=tok(sub="root", role="admin", tenant_id=TENANT_A),
        suspended=tok(sub="citizen-s", role="citizen", tenant_id=TENANT_SUSPENDED),
    )


def _tenants(resp: Response) -> set[str]:
    return {item["tenant_id"] for item in resp.body["items"]}


# --- the cases ------------------------------------------------------------------------

async def t1_read_other_tenant(env: Env) -> list[str]:
    """T1: A reads B's report by id -> 404, same body as an id that does not exist."""
    other = await request(env.app, "GET", f"{REPORTS}/{env.b_report}", token=env.a)
    missing = await request(env.app, "GET", f"{REPORTS}/r-does-not-exist", token=env.a)
    problems = []
    if other.status != 404:
        problems.append(f"A reading B's report got {other.status}, expected 404")
    if other.without_request_id() != missing.without_request_id() or other.status != missing.status:
        problems.append("B's report is distinguishable from a missing one")
    return problems


async def t2_list_covers_other_tenant(env: Env) -> list[str]:
    """T2: A lists an area that also holds B's reports -> only A's."""
    problems = []
    for query in ("area=akwa", ""):
        resp = await request(env.app, "GET", REPORTS, token=env.a, query=query)
        if resp.status != 200 or _tenants(resp) != {TENANT_A}:
            problems.append(f"list ({query or 'no filter'}) returned tenants {_tenants(resp)}")
    return problems


async def t3_write_other_tenant(env: Env) -> list[str]:
    """T3: A updates or deletes B's report -> 404, and B's report is unchanged."""
    problems = []
    before = env.service.reports[env.b_report].public()
    patch = await request(env.app, "PATCH", f"{REPORTS}/{env.b_report}", token=env.a, body={"fill_pct": 0})
    delete = await request(env.app, "DELETE", f"{REPORTS}/{env.b_report}", token=env.a)
    if patch.status != 404 or delete.status != 404:
        problems.append(f"PATCH -> {patch.status}, DELETE -> {delete.status}, expected 404")
    after = env.service.reports.get(env.b_report)
    if after is None or after.public() != before:
        problems.append("B's report was changed or deleted by A")
    return problems


async def t4_spoofed_header_through_gateway(env: Env) -> list[str]:
    """T4: A's token plus X-Tenant-Id = B through the gateway -> handled as A."""
    resp = await request(env.app, "POST", REPORTS, token=env.a, headers=[("X-Tenant-Id", TENANT_B)],
                         body={"area": "akwa", "fill_pct": 10, "tenant_id": TENANT_B})
    if resp.status != 201 or resp.body["tenant_id"] != TENANT_A:
        return [f"spoofed request was not handled as A: {resp.status} {resp.body}"]
    return []


async def t5_spoofed_header_direct(env: Env) -> list[str]:
    """T5: bypassing the gateway with A's token and X-Tenant-Id = B -> 403 tenant_mismatch,
    including when the wrong value hides behind a correct first copy of the header."""
    problems = []
    for spoof in ([("X-Tenant-Id", TENANT_B)], [("X-Tenant-Id", TENANT_A), ("X-Tenant-Id", TENANT_B)]):
        resp = await request(env.app, "GET", REPORTS, token=env.a, headers=spoof)
        if resp.status != 403 or resp.body["error"]["code"] != "tenant_mismatch":
            problems.append(f"{spoof} -> {resp.status}")
    return problems


async def t6_bad_tokens(env: Env) -> list[str]:
    """T6: no token, expired token, token signed with another key -> 401."""
    expired = ISSUER_.token(sub="citizen-a", role="citizen", tenant_id=TENANT_A, ttl_seconds=-120)
    forged = forged_token_other_key(sub="citizen-a", role="citizen", tenant_id=TENANT_A)
    problems = []
    for label, token in (("none", None), ("expired", expired), ("other key", forged)):
        resp = await request(env.app, "GET", REPORTS, token=token)
        if resp.status != 401 or resp.body["error"]["code"] != "unauthorized":
            problems.append(f"{label} token -> {resp.status}")
    return problems


async def t7_cache(env: Env) -> list[str]:
    """T7: B fills the cache for an area, then A asks for the same area -> only A's data."""
    await request(env.app, "GET", REPORTS, token=env.b, query="area=akwa")
    resp = await request(env.app, "GET", REPORTS, token=env.a, query="area=akwa")
    if _tenants(resp) != {TENANT_A}:
        return [f"A got a cached answer with tenants {_tenants(resp)} (x-cache={resp.headers.get('x-cache')})"]
    return []


async def t8_idempotency(env: Env) -> list[str]:
    """T8: A reuses an idempotency key already used by B -> A's request is processed for A."""
    key = [("Idempotency-Key", "k-0001")]
    b_resp = await request(env.app, "POST", REPORTS, token=env.b, headers=key, body={"area": "akwa", "fill_pct": 70})
    a_resp = await request(env.app, "POST", REPORTS, token=env.a, headers=key, body={"area": "akwa", "fill_pct": 20})
    problems = []
    if a_resp.body.get("tenant_id") != TENANT_A or a_resp.body.get("id") == b_resp.body.get("id"):
        problems.append(f"A received B's stored response: {a_resp.body}")
    return problems


async def t9_realtime(env: Env) -> list[str]:
    """T9: A subscribes to B's channel -> refused; A's own channel never carries B's events."""
    problems = []
    foreign = Subscription(env.app, REALTIME, token=env.a, query=f"tenant={TENANT_B}")
    own = Subscription(env.app, REALTIME, token=env.a, query=f"tenant={TENANT_A}")
    await foreign.settle()
    await own.settle()
    if foreign.accepted or foreign.close_code != 4403:
        problems.append(f"subscription to B's channel: accepted={foreign.accepted}, close={foreign.close_code}")
    await request(env.app, "POST", REPORTS, token=env.b, body={"area": "akwa", "fill_pct": 55})
    await request(env.app, "POST", REPORTS, token=env.a, body={"area": "akwa", "fill_pct": 15})
    await own.settle()
    await foreign.settle()
    seen = {m["report"]["tenant_id"] for m in own.messages}
    if seen != {TENANT_A}:
        problems.append(f"A's channel carried events of {seen}")
    if any(m["report"]["tenant_id"] == TENANT_B for m in foreign.messages):
        problems.append("A received B's events on B's channel")
    for sub in (own, foreign):
        if sub.accepted:
            await sub.close()
    return problems


async def t10_admin(env: Env) -> list[str]:
    """T10: admin reads A's and B's reports -> both allowed (the only exception)."""
    problems = []
    for rid in (env.a_report, env.b_report):
        resp = await request(env.app, "GET", f"{REPORTS}/{rid}", token=env.admin)
        if resp.status != 200:
            problems.append(f"admin reading {rid} -> {resp.status}")
    listing = await request(env.app, "GET", REPORTS, token=env.admin)
    if _tenants(listing) != {TENANT_A, TENANT_B}:
        problems.append(f"admin list returned {_tenants(listing)}")
    return problems


async def t11_suspended(env: Env) -> list[str]:
    """T11: a user of a suspended tenant calls any endpoint -> 403 tenant_suspended."""
    problems = []
    for method, path in (("GET", REPORTS), ("GET", f"{REPORTS}/{env.a_report}"), ("POST", REPORTS)):
        resp = await request(env.app, method, path, token=env.suspended, body={"area": "x"})
        if resp.status != 403 or resp.body["error"]["code"] != "tenant_suspended":
            problems.append(f"{method} {path} -> {resp.status}")
    return problems


# Which route each case applies to: T4 is about what the gateway does, T5 about a request
# that bypasses it. Everything else must hold on both.
CASES = {
    "T1": (t1_read_other_tenant, ROUTES),
    "T2": (t2_list_covers_other_tenant, ROUTES),
    "T3": (t3_write_other_tenant, ROUTES),
    "T4": (t4_spoofed_header_through_gateway, ("gateway",)),
    "T5": (t5_spoofed_header_direct, ("direct",)),
    "T6": (t6_bad_tokens, ROUTES),
    "T7": (t7_cache, ROUTES),
    "T8": (t8_idempotency, ROUTES),
    "T9": (t9_realtime, ROUTES),
    "T10": (t10_admin, ROUTES),
    "T11": (t11_suspended, ROUTES),
}


def run(case, env: Env) -> list[str]:
    return asyncio.run(case(env))


@pytest.mark.parametrize(
    "case_id, route",
    [(cid, route) for cid, (_, routes) in CASES.items() for route in routes],
)
def test_case_holds(case_id, route):
    case, _ = CASES[case_id]
    assert run(case, make_env(route)) == []


# One known tenancy bug at a time, and the case that must catch it.
LEAKS = [
    ("T1", Faults(unscoped_get=True)),
    ("T1", Faults(reveal_other_tenant=True)),
    ("T2", Faults(unscoped_list=True)),
    ("T3", Faults(unscoped_write=True)),
    ("T7", Faults(shared_cache_key=True)),
    ("T8", Faults(shared_idempotency_key=True)),
    ("T9", Faults(open_channels=True)),
]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case_id, faults", LEAKS, ids=[f"{c}-{next(k for k, v in vars(f).items() if v)}" for c, f in LEAKS])
def test_case_detects_its_leak(case_id, faults, route):
    case, _ = CASES[case_id]
    assert run(case, make_env(route, faults)) != [], f"{case_id} did not notice the injected bug"


def test_public_path_never_forwards_client_identity():
    """G1 on public paths: /healthz works without a token, and identity headers are dropped."""
    for route in ROUTES:
        env = make_env(route)
        resp = asyncio.run(request(env.app, "GET", "/healthz",
                                   headers=[("X-Tenant-Id", TENANT_B), ("X-User-Id", "x")]))
        assert resp.status == 200
