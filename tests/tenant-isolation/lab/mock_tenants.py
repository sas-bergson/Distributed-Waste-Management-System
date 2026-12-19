"""Mock of Feature 15 (Tenant CRUD) for the tenant-isolation lab.

Feature 15 is not merged yet. The guard only needs one question answered about a
tenant — "does it exist, and is it active?" — so this mock implements exactly
that, with the three tenants every isolation case uses:

    district-a          active
    district-b          active
    district-suspended  suspended

Tenant ids are opaque strings here, because Feature 15 has not decided between
slugs and UUIDs yet (see docs/api/common/tenant-guard.yaml, open decision 1).
"""

from __future__ import annotations

from dataclasses import dataclass, field

TENANT_A = "district-a"
TENANT_B = "district-b"
TENANT_SUSPENDED = "district-suspended"


@dataclass
class MockTenantDirectory:
    """In-memory tenant registry with the same answer shape the real one will give."""

    _status: dict[str, str] = field(
        default_factory=lambda: {
            TENANT_A: "active",
            TENANT_B: "active",
            TENANT_SUSPENDED: "suspended",
        }
    )

    def status(self, tenant_id: str) -> str | None:
        """Return "active", "suspended", or None when the tenant does not exist."""
        return self._status.get(tenant_id)

    def suspend(self, tenant_id: str) -> None:
        self._status[tenant_id] = "suspended"

    def activate(self, tenant_id: str) -> None:
        self._status[tenant_id] = "active"
