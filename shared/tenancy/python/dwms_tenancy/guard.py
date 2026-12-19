"""Tenant guard for DWMS services (Feature 17, rules G3-G7).

Implements docs/api/common/tenant-guard.yaml for Python services. Framework-free on
purpose: FastAPI, Starlette or a worker can all call these functions, and the
ASGI middleware in `asgi.py` wraps them for HTTP services.

The rules this module enforces:

- G3  The access token is re-validated here; its `tenant_id` is the only source of
      truth. A request whose `X-Tenant-Id` header disagrees is rejected (403
      `tenant_mismatch`): it bypassed the gateway, or the gateway failed to strip it.
- G5  Cross-tenant access only for `admin`, through one explicit check
      (`tenant_scope`), never because a tenant value is missing.
- G6  Shared state is keyed by tenant (`tenant_key`).
- Suspended tenants are refused (403 `tenant_suspended`).
- If the tenant registry cannot answer, the guard fails closed (503
  `tenancy_unavailable`): an outage never turns into "let everyone in".
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import quote

import jwt

ADMIN_ROLE = "admin"
REQUIRED_CLAIMS = ("sub", "role", "tenant_id", "exp", "iss", "aud")


class TenantGuardError(Exception):
    """A request refused by the guard, rendered with the DWMS error envelope."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message

    def envelope(self, request_id: str) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "request_id": request_id}}


def unauthorized(message: str = "A valid access token is required.") -> TenantGuardError:
    return TenantGuardError(401, "unauthorized", message)


@dataclass(frozen=True)
class Principal:
    """The verified caller. Built only from a validated token, never from headers."""

    sub: str
    role: str
    tenant_id: str

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN_ROLE


class TenantDirectory(Protocol):
    """What the guard needs from Feature 15: does the tenant exist, is it active?

    Return "active", "suspended" (or any other non-active state), or None when the
    tenant does not exist. Raise any exception when the registry cannot answer; the
    guard then fails closed with 503.

    Required policy (docs/api/common/tenant-guard.yaml, "When the tenant registry cannot
    answer"): time out after 500 ms, no retries inside the request, cache answers for at
    most 30 s per tenant_id, and never serve an expired answer while the registry is down.
    """

    def status(self, tenant_id: str) -> str | None: ...


class TokenVerifier:
    """Verifies RS256 access tokens as ADR-0001 specifies.

    `keys` maps a key id (`kid`) to a public key. Services load it from the gateway's
    JWKS (`/.well-known/jwks.json`); the lab passes the mock issuer's key directly.
    """

    def __init__(self, keys: dict[str, Any], *, issuer: str, audience: str, leeway: int = 30) -> None:
        if not keys:
            raise ValueError("at least one verification key is required")
        self._keys = dict(keys)
        self._issuer = issuer
        self._audience = audience
        self._leeway = leeway

    @classmethod
    def from_jwks(cls, jwks: dict[str, Any], *, issuer: str, audience: str) -> TokenVerifier:
        keys = {k["kid"]: jwt.PyJWK.from_dict(k).key for k in jwks.get("keys", []) if "kid" in k}
        return cls(keys, issuer=issuer, audience=audience)

    def verify(self, token: str) -> Principal:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise unauthorized("Malformed access token.") from exc
        if header.get("alg") != "RS256":
            raise unauthorized("Unsupported token algorithm.")
        key = self._keys.get(header.get("kid", ""))
        if key is None:
            raise unauthorized("Unknown signing key.")
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self._issuer,
                audience=self._audience,
                leeway=self._leeway,
                options={"require": list(REQUIRED_CLAIMS)},
            )
        except jwt.ExpiredSignatureError as exc:
            raise unauthorized("The access token has expired.") from exc
        except jwt.PyJWTError as exc:
            raise unauthorized("Invalid access token.") from exc
        values = [claims.get(name) for name in ("sub", "role", "tenant_id")]
        if not all(isinstance(v, str) and v.strip() for v in values):
            raise unauthorized("The access token is missing sub, role or tenant_id.")
        sub, role, tenant_id = values
        return Principal(sub=sub, role=role, tenant_id=tenant_id)


def bearer_token(authorization: str | None) -> str:
    """Extract the token from an `Authorization: Bearer ...` header (401 if absent)."""
    if not authorization:
        raise unauthorized()
    scheme, _, token = authorization.strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise unauthorized()
    return token.strip()


def authenticate(
    *,
    authorization: str | None,
    tenant_header: str | Sequence[str] | None,
    verifier: TokenVerifier,
    directory: TenantDirectory,
) -> Principal:
    """Run the full service-side guard for one request and return the caller.

    Order matters: authenticate first (401), then compare the trusted header with the
    token (G3), then check the tenant itself (unknown or suspended -> 403, registry
    down -> 503).

    `tenant_header` may hold several values when a request carries the header more
    than once. Every copy must equal the token's tenant: a matching first copy can
    never hide a different second one.
    """
    principal = verifier.verify(bearer_token(authorization))
    if tenant_header is None:
        values: list[str] = []
    elif isinstance(tenant_header, str):
        values = [tenant_header]
    else:
        values = list(tenant_header)
    if any(value.strip() != principal.tenant_id for value in values):
        raise TenantGuardError(403, "tenant_mismatch", "Tenant header does not match the access token.")
    try:
        status = directory.status(principal.tenant_id)
    except Exception as exc:  # the registry is down or slow: fail closed, never open
        raise TenantGuardError(
            503, "tenancy_unavailable", "Tenant check is temporarily unavailable. Retry later."
        ) from exc
    if status is None:
        raise TenantGuardError(403, "tenant_forbidden", "You do not have access to this tenant.")
    if status != "active":
        raise TenantGuardError(403, "tenant_suspended", "This tenant is suspended.")
    return principal


def tenant_scope(principal: Principal) -> str | None:
    """The tenant every query must filter by (G4/G5).

    Returns None ONLY for `admin` — the single, explicit cross-tenant exception.
    Every other caller gets its own tenant; there is no path where a missing value
    widens the scope.
    """
    if principal.is_admin:
        return None
    if not principal.tenant_id:
        raise TenantGuardError(403, "tenant_forbidden", "You do not have access to this tenant.")
    return principal.tenant_id


def require_tenant(principal: Principal, target_tenant_id: str) -> None:
    """For requests that *name* a tenant (e.g. /tenants/{id}): 403 unless own tenant or admin."""
    if principal.is_admin or principal.tenant_id == target_tenant_id:
        return
    raise TenantGuardError(403, "tenant_forbidden", "You do not have access to this tenant.")


def _key_part(value: str) -> str:
    # Percent-encode everything except unreserved characters, so ':' (the separator)
    # and '%' can never appear inside a part. Encoding is injective: two different
    # (tenant, parts) tuples always give two different keys.
    return quote(value, safe="")


def tenant_key(tenant_id: str, *parts: str) -> str:
    """A cache / idempotency / channel key that always starts with the tenant (G6).

    Format: ``tenant:<enc(tenant_id)>:<enc(part)>:...`` where ``enc`` is percent-
    encoding with no safe characters. The tenant id stays opaque: any non-blank
    string is accepted, including ones that contain ':' (``a:b`` becomes ``a%3Ab``),
    and no choice of tenant id or parts can produce another tenant's key.
    """
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id is required for a tenant-scoped key")
    return ":".join(("tenant", _key_part(tenant_id), *(_key_part(str(p)) for p in parts)))
