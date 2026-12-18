"""Black-box setup for the Feature 18 contract tests.

The tests call a running Location Reporting Service over HTTP, like a real client.

    BASE_URL           where the service runs, e.g. http://localhost:8001
    DEV_PRIVATE_KEY    PEM file that signs test tokens; the service must trust the matching
                       public key (services/locations/scripts/dev_token.py creates both)

Without BASE_URL the tests are skipped instead of failing for the wrong reason.
"""

import os
import time
import uuid
from collections.abc import Callable

import pytest

# Missing test dependencies skip the suite instead of failing on import
# (install them with: pip install -r tests/integration/requirements.txt).
httpx = pytest.importorskip("httpx")
jwt = pytest.importorskip("jwt")

BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")


@pytest.fixture(scope="session")
def api() -> httpx.Client:
    if not BASE_URL:
        pytest.skip("set BASE_URL to a running Location Reporting Service")
    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        yield client


@pytest.fixture(scope="session")
def private_key() -> str:
    path = os.environ.get("DEV_PRIVATE_KEY")
    if not path:
        pytest.skip("set DEV_PRIVATE_KEY to the PEM file that signs test tokens")
    with open(path, encoding="utf-8") as f:
        return f.read()


@pytest.fixture(scope="session")
def district() -> str:
    """A fresh district per run, so tests never see reports from earlier runs."""
    return f"e2e-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def token(private_key: str, district: str) -> Callable[..., dict[str, str]]:
    """Authorization header for an ADR-0001 access token (RS256, iss, aud, sub, role, tenant_id)."""

    def make(
        role: str = "field_agent", tenant: str | None = None, sub: str | None = None
    ) -> dict[str, str]:
        now = int(time.time())
        claims = {
            "iss": "dwms-auth-service",
            "aud": "dwms-microservices",
            "sub": sub or str(uuid.uuid4()),
            "role": role,
            "tenant_id": tenant or district,
            "iat": now,
            "exp": now + 900,
        }
        return {"Authorization": "Bearer " + jwt.encode(claims, private_key, algorithm="RS256")}

    return make
