import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "shared" / "tenancy" / "python"))
sys.path.insert(0, str(ROOT / "tests" / "tenant-isolation"))

from dwms_tenancy import TokenVerifier  # noqa: E402
from lab.mock_issuer import AUDIENCE, ISSUER, MockIssuer  # noqa: E402
from lab.mock_tenants import MockTenantDirectory  # noqa: E402


@pytest.fixture(scope="session")
def issuer() -> MockIssuer:
    return MockIssuer()


@pytest.fixture
def directory() -> MockTenantDirectory:
    return MockTenantDirectory()


@pytest.fixture(scope="session")
def verifier(issuer: MockIssuer) -> TokenVerifier:
    # Loaded the way a real service will: from the gateway's published JWKS.
    return TokenVerifier.from_jwks(issuer.jwks(), issuer=ISSUER, audience=AUDIENCE)
