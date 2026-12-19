"""Mock of Feature 12 (JWT login & refresh) for the tenant-isolation lab.

Feature 12 is not merged yet (its first PR, #98, was closed). As the maintainer asked in #111, Feature 17
works against a mock of the APIs it depends on. This issuer signs RS256 access
tokens with the same claims and checks as ADR-0001:

    sub, role, tenant_id, iss = "dwms-auth-service", aud = "dwms-microservices", exp

A fresh key pair is generated in memory for each run; no key is ever written to disk
or committed. Swap this mock for the real gateway JWKS once Feature 12 lands.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

ISSUER = "dwms-auth-service"
AUDIENCE = "dwms-microservices"
ACCESS_TOKEN_SECONDS = 15 * 60  # ADR-0001


def _new_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@dataclass
class MockIssuer:
    """Signs access tokens like the gateway will, and publishes the matching JWKS."""

    kid: str = field(default_factory=lambda: f"lab-{uuid.uuid4().hex[:8]}")
    issuer: str = ISSUER
    audience: str = AUDIENCE
    _key: rsa.RSAPrivateKey = field(default_factory=_new_key, repr=False)

    @property
    def public_key(self) -> rsa.RSAPublicKey:
        return self._key.public_key()

    def jwks(self) -> dict[str, Any]:
        """The document the gateway serves at /.well-known/jwks.json."""
        jwk = json.loads(RSAAlgorithm.to_jwk(self.public_key))
        jwk.update({"kid": self.kid, "use": "sig", "alg": "RS256"})
        return {"keys": [jwk]}

    def token(
        self,
        *,
        sub: str,
        role: str,
        tenant_id: str,
        ttl_seconds: int = ACCESS_TOKEN_SECONDS,
        drop: tuple[str, ...] = (),
        **overrides: Any,
    ) -> str:
        """Mint an access token. `overrides` replace claims; `drop` removes them."""
        now = int(time.time())
        claims: dict[str, Any] = {
            "sub": sub,
            "role": role,
            "tenant_id": tenant_id,
            "iss": self.issuer,
            "aud": self.audience,
            "iat": now,
            "exp": now + ttl_seconds,
        }
        claims.update(overrides)
        for name in drop:
            claims.pop(name, None)
        return jwt.encode(claims, self._key, algorithm="RS256", headers={"kid": self.kid})


def forged_token_other_key(*, sub: str, role: str, tenant_id: str, kid: str | None = None) -> str:
    """A well-formed token signed by an attacker's key (must be rejected).

    Pass the real issuer's `kid` to simulate an attacker who copied the key id.
    """
    attacker = MockIssuer() if kid is None else MockIssuer(kid=kid)
    return attacker.token(sub=sub, role=role, tenant_id=tenant_id)


def unsigned_token(*, sub: str, role: str, tenant_id: str) -> str:
    """An `alg: none` token with no signature (must be rejected)."""
    now = int(time.time())
    claims = {
        "sub": sub,
        "role": role,
        "tenant_id": tenant_id,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + ACCESS_TOKEN_SECONDS,
    }
    return jwt.encode(claims, key=None, algorithm="none")
