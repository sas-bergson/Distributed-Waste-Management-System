# Feature 43 diagrams

Diagrams explain *which behaviours* the tests cover. Test IDs (A1, B2, ...) refer to the
[test plan](fr-offline-e2e-test-plan.md).

## 1. Use cases

Mermaid has no native UML use-case diagram, so actors are hexagons and use cases are
rounded shapes inside the system boundary. An arrow labelled *not covered* leads to a
use case that this PR does not test.

```mermaid
flowchart LR
    FA{{Field agent}}
    CIT{{Citizen}}
    API{{Report API<br/>Feature 18}}
    SW{{Service worker<br/>Feature 44}}

    subgraph SYS["Reporter app (Feature 43)"]
        UC1(["UC1 Fill and validate report<br/>A1 to A6, A8d, A8e"])
        UC2(["UC2 Capture location<br/>GPS or manual pin<br/>A7, A8 to A8c"])
        UC3(["UC3 Submit while online<br/>A9 to A13"])
        UC4(["UC4 Queue report while offline<br/>B1 to B4"])
        UC5(["UC5 Sync queued reports<br/>B5 to B8"])
        UC6(["UC6 Handle sync errors<br/>B9, B10, B11"])
        UC7(["UC7 Avoid duplicates<br/>B12 to B14"])
        UC8(["UC8 Attach photo"])
        UC9(["UC9 See report on map"])
    end

    FA --> UC1
    CIT --> UC1
    FA --> UC2
    FA --> UC4
    UC1 -. include .-> UC2
    UC1 --> UC3
    UC1 --> UC4
    UC4 --> UC5
    UC5 --> UC6
    UC5 --> UC7
    UC3 --> API
    UC5 --> API
    SW -. caches app shell .-> UC4
    UC1 -. not covered .-> UC8
    UC5 -. not covered .-> UC9
```

| Use case | Covered by | Not covered because |
|---|---|---|
| UC1 to UC7 | Playwright specs | |
| UC8 Attach photo | `test.fixme` | Feature 19 not merged |
| UC9 See report on map | Manual check D3, real-stack e2e later | Needs Objective 2 map and real database |
| App shell offline cold start | Not tested here | Feature 44 owns it (PR #102) |

## 2. Offline submit and sync (sequence)

```mermaid
sequenceDiagram
    actor U as Field agent
    participant F as Report form
    participant Q as IndexedDB outbox
    participant API as Report API

    U->>F: Fill form, press Submit (offline)
    F->>F: Validate (A4 to A8e)
    F->>Q: Store QueuedReport (local_id, payload, state=pending)
    F-->>U: Queue count = 1 (B2)
    Note over U,Q: Reload or close the tab: record survives (B3, B4)
    U->>F: Connection returns
    F->>Q: Read oldest pending item (FIFO, B6)
    F->>API: POST /reports with Idempotency-Key = local_id
    alt 201 Created
        API-->>F: report id
        F->>Q: Remove item, count = 0 (B5)
    else 5xx or connection drop
        API--xF: error
        F->>Q: Keep item, retry later with SAME key (B8, B11, B12)
    else 422 validation error
        API-->>F: problem details
        F->>Q: Mark failed, stop retrying (B9)
    else 401 expired token
        API-->>F: unauthorized
        F->>Q: Keep item untouched (B10)
    end
```

## 3. Queue item states

The contract defines four stored states (`pending`, `syncing`, `failed`, `synced`).
Transitions marked *(assumed)* are our expectation and are not written in the contract:
confirm them with the implementer.

```mermaid
stateDiagram-v2
    [*] --> pending: submit while offline (B2)
    pending --> syncing: connection returns (B5)
    syncing --> synced: 200 or 201 (B5)
    syncing --> pending: 5xx or drop, attempts + 1 (B8, B11)
    syncing --> failed: 422 (B9)
    syncing --> pending: 401, kept for re-login (assumed) (B10)
    synced --> [*]
    failed --> [*]: user discards or edits (assumed)
```

## 4. Traceability: requirement to tests

| Requirement (source) | Tests |
|---|---|
| "GPS capture plus manual pin-drop fallback" (README, Key features) | A7, A8, A8b, A8c |
| "Offline-first reporting for field agents with deferred sync" (README) | B2 to B14 |
| "Report is queued locally and synced" (README, Usage scenarios) | B2, B5 |
| Amount buckets from the palette (README, Dimension A) | A2 |
| `ReportCreate` rejects unknown fields, description max 500 (Feature 18) | A8d, A8e |
| `observed_at` keeps the time seen, not the sync time (Feature 44 contract) | B7 |
| Replay is safe (Feature 20, Feature 44) | B12, B13, B14 |
| "Location appears on the map after sync" (README) | **Gap**: manual check D3 only |
