"""DWMS shared tenant guard (Feature 17). See docs/api/common/tenant-guard.yaml."""

from .asgi import TenantGuardMiddleware
from .ids import new_ulid
from .guard import (
    ADMIN_ROLE,
    Principal,
    TenantDirectory,
    TenantGuardError,
    TokenVerifier,
    authenticate,
    bearer_token,
    require_tenant,
    tenant_key,
    tenant_scope,
)

__all__ = [
    "ADMIN_ROLE",
    "Principal",
    "TenantDirectory",
    "TenantGuardError",
    "TenantGuardMiddleware",
    "TokenVerifier",
    "authenticate",
    "bearer_token",
    "require_tenant",
    "tenant_key",
    "new_ulid",
    "tenant_scope",
]
