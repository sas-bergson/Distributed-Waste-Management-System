"""In-memory store for the map-tiles service (Objective 2, Feature 28)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class WasteLocation:
    waste_id: int
    tenant_id: str
    lon: float
    lat: float
    amount_bucket: str
    road_condition: str
    waste_type: str
    reported_at: int
    stale: bool
    request_state: str


@dataclass
class RoadSegment:
    road_id: int
    tenant_id: str
    coords: list
    road_condition: str
    name: str


@dataclass
class Store:
    waste: list = field(default_factory=list)
    roads: list = field(default_factory=list)

    def waste_for(self, tenant_id):
        return [w for w in self.waste if w.tenant_id == tenant_id]

    def roads_for(self, tenant_id):
        return [r for r in self.roads if r.tenant_id == tenant_id]


def seed():
    s = Store()
    now = int(time.time())
    s.waste.append(WasteLocation(1, "tenant-a", 7.4597, 41.3191, "low", "good", "plastic", now - 3600, False, "none"))
    s.waste.append(WasteLocation(2, "tenant-a", 7.4605, 41.3198, "high", "degraded", "organic", now - 10 * 86400, True, "requested"))
    s.roads.append(RoadSegment(1, "tenant-a", [(7.4590, 41.3185), (7.4610, 41.3200)], "good", "Via Roma"))
    s.waste.append(WasteLocation(10, "tenant-b", 7.4599, 41.3193, "overflow", "impassable", "metal", now - 1800, False, "assigned"))
    s.roads.append(RoadSegment(10, "tenant-b", [(7.4595, 41.3190), (7.4600, 41.3195)], "unpaved", "Strada Vecchia"))
    return s


STORE = seed()

TOKENS = {
    "token-a": "tenant-a", "tenant-a": "tenant-a", "secret-a": "tenant-a", "a": "tenant-a",
    "dev": "tenant-a", "dev-token": "tenant-a",
    "token-b": "tenant-b", "tenant-b": "tenant-b", "secret-b": "tenant-b", "b": "tenant-b",
}


def resolve_tenant(token):
    if not token:
        return None
    return TOKENS.get(token.strip())
