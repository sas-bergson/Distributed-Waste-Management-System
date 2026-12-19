# Feature 6: Staleness & TTL (Report Freshness and Validity)

**Module:** `locations` — Sub-team 6 (`Staleness TTL`)  
**Status:** Proposed (Updated with Testing Criteria)  
**References:** Discussion `#295` (`ADR 0005` / `ADR 0006`), Claim `23/IMP` (`#257`)

> **Note:** Discussion `#295` raises a **5-day report TTL** and a **30-minute bin offline rule** as open questions (`@chillanicole-cell`). Both values are documented here as proposed parameters pending final confirmation.

---

## 1. Overview & Objectives

This document specifies the temporal rules governing **data freshness (staleness)** and **report validity lifetime (TTL — Time To Live)** within the `locations` service. Specifically, it defines:

- How long a waste report remains **valid and active**;
- How **staleness on read** is dynamically evaluated from `observed_at`;
- How to distinguish an **expired/stale report** from an **offline bin**;
- How these rules apply across both **user reports** and **IoT bin telemetry**;
- How QA/Testers can **verify TTL expiration and staleness** deterministically.

### Key Concepts Separated

| Concept | Question Answered | Mechanism |
| :--- | :--- | :--- |
| **Ingestion Acceptance** | Is the incoming payload valid and non-duplicate at arrival? | `Idempotency-Key` / `<bin_id>:<measured_at>` |
| **Observation Freshness** | Does the report still reflect the current real-world state? | **Staleness on read** via `observed_at` |
| **Report Lifetime (TTL)** | How long does the report remain active before expiring? | Server-anchored **TTL** (proposed: **5 days**) |

---

## 2. Scope

### In Scope
- **Staleness on read** evaluation based on `observed_at` (`claim: 23/IMP #257`).
- Report validity window / **TTL** lifecycle (proposed: 5 days).
- Coordination between `locations.bins` registry updates (`last_seen_at`, `last fill_pct`) and open report updates (triggered only on **bucket change**).
- Separation between **report TTL (5 days)** and **bin offline threshold (30 minutes)**.
- Test scenarios and verification methods for TTL and staleness enforcement.

### Out of Scope
- Low-level MQTT broker/bridge ingestion details (`Feature 5 — MQTT Ingestion`).
- Full proximity routing logic (`ADR 0006` KNN queries and `> 90%` / `< 70%` hysteresis thresholds), except excluding stale/offline bins.
- Photo upload and storage pipeline (`F19` / `photo-svc`).

---

## 3. Temporal Definitions

| Field / Term | Definition |
| :--- | :--- |
| `measured_at` | Timestamp when the bin sensor recorded the measurement. |
| `observed_at` | Reference observation timestamp used to compute **staleness on read**. |
| `received_at` | Server-side timestamp when the API received the payload (immune to client clock skew). |
| `created_at` | Server-side timestamp when the report record was created in `locations`. |
| **Staleness on Read** | Read-time check comparing `now()` against `observed_at` to flag outdated observations without deleting the record. |
| **Report TTL** | Maximum active lifetime of a report before transitioning to `expired` (proposed: **5 days**). |
| **Offline Bin** | A bin whose `last_seen_at` in `locations.bins` exceeds the inactivity threshold (proposed: **30 minutes**). |

---

## 4. Processing & Lifecycle Flow

```text
IoT Telemetry:
  bins ──► MQTT telemetry ──► mqtt-bridge ──► IoT Report API
                                                   │
                                                   ├──► Update locations.bins (last_seen_at, fill_pct)
                                                   └──► Bucket changed? ──► Update/Create Open Report (observed_at + TTL)

User Report:
  people ──► Gateway ──► User Report API ──► Create Report (created_at, observed_at + TTL)

Read Path (GET):
  Client ──► Locations API ──► Check TTL (expired?) + Evaluate Staleness on Read (observed_at) ──► Response
```


---

# Feature 6: Staleness & TTL (Location Reporting)

## 1. Overview & Purpose

In a distributed waste management system, collection trucks, bins, and field agents continuously report location and status updates across unreliable mobile networks. Without explicit freshness guarantees, routing engines, dispatchers, and monitoring dashboards risk acting on outdated coordinates or stale bin telemetry.

This document specifies the **Staleness & Time-To-Live (TTL)** mechanism for the Location Reporting subsystem. It defines how location records are timestamped, evaluated for freshness, transitioned into a `STALE` state, and expired or evicted across distributed nodes and caches.

### Goals
- **Data Freshness Guarantee:** Ensure consumers can distinguish real-time active locations from delayed or disconnected nodes.
- **Bounded Uncertainty:** Enforce deterministic TTL windows per entity class (vehicles, smart bins, field personnel).
- **Graceful Degradation:** Retain last-known coordinates for operational visibility and auditability without polluting active dispatch calculations.
- **Partition Tolerance:** Handle clock skew and delayed network deliveries safely in distributed environments.

---

## 2. Scope & Definitions

| Term | Definition |
| :--- | :--- |
| **Event Timestamp (`reported_at`)** | UTC timestamp generated by the reporting device when the GPS/sensor reading was captured. |
| **Ingestion Timestamp (`ingested_at`)** | UTC timestamp recorded by the server upon receiving and validating the location payload. |
| **TTL (`ttl_seconds`)** | Maximum duration (in seconds) a location report remains `FRESH` before becoming `STALE`. |
| **Hard Expiry (`retention_ttl`)** | Maximum duration before a stale record is evicted from hot storage/cache and archived. |
| **Staleness Age (`age`)** | Elapsed time since the authoritative timestamp: $\text{age} = t_{\text{now}} - t_{\text{ref}}$. |

---

## 3. Architecture & Lifecycle

Every location report moves through three deterministic states managed by the Location Service and a periodic background sweeper (plus lazy evaluation on read):

1. **`FRESH`:** $0 \le \text{age} \le \text{ttl\_seconds}$. Valid for active route optimization, nearest-truck dispatch, and live map markers.
2. **`STALE`:** $\text{ttl\_seconds} < \text{age} \le \text{retention\_ttl}$. Excluded from automated dispatch; flagged with a warning indicator in UI/APIs while preserving last-known position.
3. **`EXPIRED`:** $\text{age} > \text{retention\_ttl}$. Evicted from active cache/hot store; historical trajectory remains in cold storage if auditing is enabled.

### State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> FRESH : Location update ingested\n(age = 0, timer reset)
    FRESH --> FRESH : Heartbeat / new report received\n(before TTL elapses)
    FRESH --> STALE : age > ttl_seconds\n(Lazy read check or TTL Sweeper)
    STALE --> FRESH : New valid location report received
    STALE --> EXPIRED : age > retention_ttl\n(Eviction policy triggered)
    EXPIRED --> [*] : Removed from hot state store
```

<!-- Sections 4 to 7 were not provided. -->

---

## 8. Testing & Verification Strategy

To validate that location freshness, TTL expiration, and stale-data filtering behave reliably across distributed nodes, the following test matrix and verification tools are defined.

### Recommended Testing Tools
- **Unit & Integration Tests:** `pytest` (Python) or `Jest` / `Supertest` (Node.js) with deterministic clock mocking (`freezegun` or `jest.useFakeTimers()`) to simulate TTL expiration without waiting in real time.
- **API & Contract Verification:** `Postman` / `Newman` or `curl` scripts to assert `freshness.status` transitions and `include_stale` query filtering.
- **Distributed Cache & Load Testing:** `Redis CLI` (inspecting `TTL` and key eviction) and `k6` or `Locust` to simulate concurrent truck heartbeats and network delays.

### Test Cases Matrix

| Test ID | Scenario | Input / Setup | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **TC-01** | **Fresh Location Ingestion** | `POST /locations` for an active truck (`ttl_seconds = 30`), query immediately (`age = 2s`). | HTTP `200 OK`; `freshness.status` is `"FRESH"`; entity appears in `/locations/active`. |
| **TC-02** | **Lazy Staleness Detection** | Advance simulated clock by `35s` (`age > 30s`) before the background sweeper runs; call `GET /locations/{id}`. | Response immediately returns `freshness.status: "STALE"` and excludes the truck from active dispatch. |
| **TC-03** | **Recovery on Reconnect** | Send a new valid heartbeat with current UTC `reported_at` for a `STALE` entity. | State transitions back to `"FRESH"`; `expires_at` is reset to `reported_at + ttl_seconds`. |
| **TC-04** | **Out-of-Order Packet Rejection** | Send a delayed packet whose `reported_at` is older than the currently stored `reported_at`. | Live state and active TTL are not overwritten; packet is routed to historical logs only. |
| **TC-05** | **Clock Skew Clamping** | Send a payload with `reported_at` set `4s` ahead of server time (within `+5s` tolerance). | Server clamps `reported_at` to `ingested_at` so the record cannot stay artificially `FRESH`. |
| **TC-06** | **Hard Expiry & Eviction** | Advance clock past `retention_ttl` (`> 24h`) and trigger the TTL background sweeper. | Record transitions to `EXPIRED`, is evicted from hot cache/DB, and is omitted from live endpoints. |

### Sample Verification Commands (`curl`)

```bash
# 1. Submit a new truck location
curl -X POST http://localhost:8080/api/v1/locations \
  -H "Content-Type: application/json" \
  -d '{"entity_id": "truck-cm-042", "entity_type": "COLLECTION_TRUCK", "latitude": 3.8480, "longitude": 11.5021, "reported_at": "2026-12-14T10:00:00Z"}'

# 2. Query active dispatch locations (excludes STALE entities by default)
curl -X GET "http://localhost:8080/api/v1/locations/active?include_stale=false"

# 3. Query supervisor view (includes both FRESH and STALE entities)
curl -X GET "http://localhost:8080/api/v1/locations/active?include_stale=true"
```
