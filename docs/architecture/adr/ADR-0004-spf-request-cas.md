# ADR-0004: Idempotent SPF Request Creation and Compare-and-Swap State Transitions

## Status

Proposed (Group 6: Requests — Feature 30, Request creation + CAS). Applies to the `requests` service and to every feature that changes the state of an SPF request (Features 31, 33, 34 and 35).

## Context

### The SPF request lifecycle and its failure modes

An SPF request dispatches a collection truck to a specific waste location. Its lifecycle has six states — `REQUESTED → ASSIGNED → IN_PROGRESS → COLLECTED`, plus the terminal states `REJECTED` and `CANCELLED` — and every change must appear in an audit trail. Because each state change has a direct financial and operational cost for the municipality, the request service is exposed to the following risks:

* **Duplicate creation:** A field agent on an unstable mobile network submits a request, the response is lost, and the client retries. Without protection, the server stores two requests and two trucks may be dispatched.
* **Concurrent transitions (double dispatch):** Two operators — or one operator and an automated assignment — click "Assign" on the same request within the same second. If both writes succeed, two providers are dispatched to one location.
* **Lost updates:** Operator A assigns a request while operator B cancels it. If the second write silently overwrites the first, the assignment disappears from the state and from the audit trail.
* **Invalid or backward transitions:** A stale client tries to move a request from `COLLECTED` back to `ASSIGNED`, or skips `IN_PROGRESS`.
* **Cross-tenant access:** An operator from one district tries to change a request belonging to another district.

### Consistency objectives

DWMS deliberately favours availability for the map, bin telemetry and notifications, where a few seconds of staleness is invisible. SPF request transitions are the exception: an incorrect answer (two trucks, a lost assignment) is worse than no answer. The request service therefore follows four principles:

1. **One winner per transition:** For a given request and state, at most one concurrent transition can succeed, regardless of how many `requests` replicas are running.
2. **Safe retries:** Repeating a create after a network failure never produces a second request.
3. **Exact history:** Every successful transition produces exactly one audit entry, in order.
4. **Tenant isolation:** The tenant is taken only from the authenticated identity (ADR-0001), never from client input.

Features 31, 33 and 34 all implement transitions on top of what Feature 30 provides, so this rule must be fixed before those features start.

## Decision

We will make request creation **idempotent** and every request state transition a **compare-and-swap (CAS)** on a per-request version number, enforced by PostgreSQL in a single statement. All later request features reuse this mechanism rather than inventing their own.

### Idempotent request creation

* **Endpoint:** `POST /v1/api/requests`, routed by the gateway to the `requests` service.
* **`X-Idempotency-Key` is allowed and recommended, but optional** (a client-generated ULID or UUID).
  * Clients that may retry — the dashboard and the field-agent app — should always send it.
  * Clients that omit it are still protected against a duplicate dispatch by the one-active-request rule below.
* **Key storage:** Keys are scoped to `(tenant_id, user_id, key)` and retained for **24 hours**, together with a hash of the request body and the stored response.

| Situation | Response |
|---|---|
| New key (or no key), valid body | `201 Created`, `Location: /v1/api/requests/{id}`, `ETag: "1"`, body with `state: "REQUESTED"` |
| Same key, same body (a retry) | The **stored** response replayed unchanged (same status, body and `Location`) |
| Same key, different body | `422`, `code: IDEMPOTENCY_KEY_REUSED` |
| Same key while the first call is still running | `409`, `code: IDEMPOTENCY_IN_PROGRESS` — retry shortly |
| An active request already exists for this location (including a retry sent without a key) | `409`, `code: ACTIVE_REQUEST_EXISTS`, with the existing request's `id` |

* **Replay returns the stored response:** A retry receives the original `201` rather than a fresh `200`, so a retrying client cannot tell a replay from the original and never has to branch on 200 vs 201.
* **One active request per waste location:** At most one request per `(tenant_id, location_id)` may be in `REQUESTED`, `ASSIGNED` or `IN_PROGRESS`. A partial unique index enforces this, so it holds even when two operators with different keys request the same location at once. After `COLLECTED`, `REJECTED` or `CANCELLED`, a new request may be created.
* **Location check through the Locations API:** The location is verified through the Locations HTTP API, never by reading the `locations` schema. If Locations is unreachable, creation returns `503` rather than storing an unverified request.

### Compare-and-swap on every transition

Each request row carries an integer `version`, starting at `1` and incremented on every transition. A transition succeeds only if the request is still in the expected state **and** at the version the client last read:

```sql
UPDATE requests.spf_requests
   SET state       = :to_state,
       provider_id = COALESCE(:provider_id, provider_id),
       version     = version + 1,
       updated_at  = now()
 WHERE id        = :request_id
   AND tenant_id = :tenant_id      -- from X-Tenant-Id, injected by the gateway from the JWT
   AND state     = :from_state     -- the transition's precondition
   AND version   = :expected_version
RETURNING version;
```

* **1 row updated:** The caller won. Return `200` with the new representation and `ETag: "<new version>"`.
* **0 rows updated:** Re-read the row **within the tenant**:
  * not found → `404` (the service does not reveal whether the id exists in another tenant);
  * found → `409 Conflict`, `code: REQUEST_STATE_CONFLICT`, with the current `state` and `version` so the client can refresh and decide.
* **Expected version via `If-Match`:** The client sends `If-Match: "<version>"`, using the `ETag` from its last read. A transition without `If-Match` returns `428 Precondition Required`.
* **The `WHERE` clause is the check:** No transition may read the state, decide in application code, and then write in a separate statement.

### Allowed transitions

The `requests` service rejects any transition not in this table before it reaches the database (`409`, `code: INVALID_TRANSITION`). Each guard is checked by the feature that owns the transition.

| From | To | Guard | Owning feature |
|---|---|---|---|
| — | `REQUESTED` | Valid location, no active request for it | 30 |
| `REQUESTED` | `ASSIGNED` | `provider_id` set, provider has capacity | 31 |
| `REQUESTED` | `REJECTED` | `reason` required | 34 |
| `REQUESTED` | `CANCELLED` | Caller is the request owner | 34 |
| `ASSIGNED` | `IN_PROGRESS` | Acknowledged by the SPF worker | 33 |
| `ASSIGNED` | `REJECTED` | SPF unavailable | 34 |
| `ASSIGNED` | `CANCELLED` | Caller is the request owner | 34 |
| `IN_PROGRESS` | `COLLECTED` | Location fill level reset to empty | 33 |
| `IN_PROGRESS` | `CANCELLED` | Emergency only | 34 |

`COLLECTED`, `REJECTED` and `CANCELLED` are terminal. There are no backward transitions.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED : POST /v1/api/requests
    REQUESTED --> ASSIGNED : assign (CAS)
    REQUESTED --> REJECTED : reject (CAS)
    REQUESTED --> CANCELLED : cancel (CAS)
    ASSIGNED --> IN_PROGRESS : start (CAS)
    ASSIGNED --> REJECTED : reject (CAS)
    ASSIGNED --> CANCELLED : cancel (CAS)
    IN_PROGRESS --> COLLECTED : collect (CAS)
    IN_PROGRESS --> CANCELLED : emergency cancel (CAS)
    COLLECTED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

### Atomic audit and post-commit events

* **State and audit commit together:** The CAS `UPDATE` and the insert of its audit row (from state, to state, new version, actor from `X-User-Id`, `X-Request-Id`, timestamp) run in **one database transaction**. A transition without an audit row cannot exist. The audit trail's design is owned by Feature 31; this ADR only requires the atomicity.
* **Events follow the commit:** Events for the Real-Time Channel and the Notification Worker are published **after** the commit. If publishing fails, the state change stands and clients catch up on refresh. The delivery mechanism is owned by Features 37 and 38.

### Example: two operators assign the same request

```mermaid
sequenceDiagram
    autonumber
    participant A as Operator A
    participant B as Operator B
    participant GW as Gateway
    participant RQ as Requests service
    participant DB as PostGIS (requests schema)

    A->>GW: GET /v1/api/requests/abc-123
    GW->>RQ: (X-Tenant-Id, X-User-Id injected)
    RQ-->>A: 200, state REQUESTED, ETag "1"
    B->>GW: GET /v1/api/requests/abc-123
    RQ-->>B: 200, state REQUESTED, ETag "1"
    A->>GW: assign, If-Match "1"
    B->>GW: assign, If-Match "1"
    GW->>RQ: A's assign
    RQ->>DB: UPDATE ... WHERE state='REQUESTED' AND version=1
    DB-->>RQ: 1 row (version is now 2)
    RQ-->>A: 200, state ASSIGNED, ETag "2"
    GW->>RQ: B's assign
    RQ->>DB: UPDATE ... WHERE state='REQUESTED' AND version=1
    DB-->>RQ: 0 rows
    RQ-->>B: 409 REQUEST_STATE_CONFLICT (current: ASSIGNED, version 2)
```

The losing operator receives the standard DWMS error envelope (`code`, `message`, `request_id`) with one added field:

```json
{
  "code": "REQUEST_STATE_CONFLICT",
  "message": "Request abc-123 was changed by someone else. It is now ASSIGNED.",
  "request_id": "01HVXL...",
  "current": { "state": "ASSIGNED", "version": 2 }
}
```

The dashboard shows the new state and asks the operator to choose again. It must **not** retry automatically: a `409` means "re-read", not "try again".

These shapes are illustrative. **The OpenAPI specification in `docs/api/` is authoritative** for field names and schemas; it must not contradict the status codes, headers and rules above.

## Consequences

### Benefits

* **No double dispatch, no lost update:** Exactly one transition wins, even with many `requests` replicas, because the database serialises the conditional update.
* **Safe retries:** With a key, a resent create returns the original response; without one, it gets `409 ACTIVE_REQUEST_EXISTS` with the existing id. Either way, no second request is created.
* **Exact audit trail:** Each version number appears exactly once per request, so the history is complete and ordered.
* **Clear client signal:** A `409` with the current state tells the client what changed and what to do next.
* **Low barrier for simple clients:** Scripts, simulators and early integrations can create requests without implementing key generation.
* **One shared mechanism:** A single "apply transition with CAS" helper serves Features 31, 33, 34 and 35, and tenant isolation (Feature 17) is tested through one code path.

### Trade-offs and mitigations

* **Slower transitions:** A transition takes about 20–50 ms (CAS check plus audit row in one transaction) instead of about 2 ms for an unguarded write.
  * *Mitigation:* Transitions are infrequent (a few per request over hours), so the latency is acceptable; reads are not affected.
* **Losing operators see an error:** The second operator in a race receives `409` and must redo their action.
  * *Mitigation:* The `409` body carries the current state and version, so the dashboard (Feature 41) can refresh the card in place and explain what happened.
* **Clients must track versions:** Every client must keep the `ETag` from its last read and send `If-Match`.
  * *Mitigation:* The `ETag` is returned on every read and write, and a missing `If-Match` fails fast with `428` instead of silently overwriting.
* **New state for idempotency keys:** The key store needs a table, a cleanup job and its own tests.
  * *Mitigation:* Keys expire after 24 hours and are cleaned up by a scheduled job in the `requests` service.
* **Keyless retries receive `409`:** A client that omits the key and retries gets `409` instead of its original `201`.
  * *Mitigation:* The `409 ACTIVE_REQUEST_EXISTS` body contains the existing request's `id`, so the client can recover it; first-party clients always send a key.
* **Dependency on Locations for creation:** If the Locations service is down, no new request can be created.
  * *Mitigation:* Creation returns `503` with the error envelope; clients retry with backoff (and with the same key).

## Alternatives Considered

1. **Pessimistic row locks (`SELECT … FOR UPDATE`, then `UPDATE`).** Rejected: the lock is held across at least two round-trips and any application work in between. Under contention, operators wait on lock timeouts instead of getting an immediate `409`, and a crashed replica holds the lock until its connection times out.
2. **Distributed lock in Redis (lock per request id, then write).** Rejected: it adds a second system to the critical path. Redis is deployed for pub/sub and caching, not as a consensus store, and a lock lease can expire during a long pause while its holder still writes, so two writers can still both succeed.
3. **Accept every write and reconcile later (last-write-wins).** Rejected: when two operators assign different providers, both trucks are dispatched before reconciliation runs. Last-write-wins also silently drops the losing transition from history.
4. **`SERIALIZABLE` isolation for all `requests` transactions.** Rejected: it aborts transactions that did not actually conflict and requires a retry loop around every transaction in the service. CAS confines coordination to the one row that matters.
5. **Expected version in the JSON body instead of `If-Match`.** Rejected: `If-Match` and `ETag` are the standard HTTP mechanism for this precondition, work the same way on every transition endpoint, and need no schema change.
6. **No idempotency key; deduplicate on `(tenant_id, location_id)` only.** Rejected as the only protection: it cannot tell a network retry from a deliberate second request after the first was cancelled. The location rule stays as a business rule; the key handles retries.
7. **Make `X-Idempotency-Key` mandatory (missing key → `400`).** Rejected: it forces every client to generate and store keys, while the one-active-request rule already prevents a duplicate dispatch for clients that do not send one. The key improves the retry experience; it is not the safety guarantee.

## Distributed Systems Considerations

* **Partitions and database failover:** During a partition between the `requests` service and the primary database, or during a primary failover, transitions fail with `503` instead of being accepted. This is the deliberate choice of consistency over availability for this path; clients retry with backoff.
* **Read replicas and stale versions:** If request reads are ever served from a replica, a client may receive an `ETag` that is already out of date. This is safe — the next transition fails with `409` and returns the current version — but transitions themselves must always run on the primary.
* **Many service replicas, no coordination:** Because the database enforces the condition, `requests` replicas need no shared lock, leader election or sticky sessions. Scaling the service horizontally does not weaken the guarantee.
* **Event ordering:** Post-commit events may arrive at the Real-Time Channel out of order or more than once. Every event carries the request's `version`; consumers ignore any event whose version is not newer than the one they already hold.
* **Idempotency key expiry:** Key expiry is measured on the database clock, not on service hosts, so clock skew between replicas cannot shorten or extend the 24-hour window.

## Verification

Each rule can be proven with an automated test:

| Rule | Test |
|---|---|
| One winner per transition | Fire N concurrent `assign` calls with the same `If-Match`; exactly one `200`, N−1 `409`, version advanced by exactly 1, exactly one audit row. |
| Stale version rejected | Transition with an old `If-Match`; expect `409` with the current `state` and `version`. |
| Missing precondition | Transition without `If-Match`; expect `428`. |
| Invalid transition | `COLLECTED → ASSIGNED`; expect `409 INVALID_TRANSITION` and no audit row. |
| Idempotent create | Repeat `POST` with the same key and body; identical response, one row in the database. |
| Key reuse | Same key, different body; expect `422`. |
| Keyless create | `POST` without a key; expect `201`. |
| Keyless retry | Repeat that `POST` without a key; expect `409 ACTIVE_REQUEST_EXISTS` with the first request's `id`, and still one row. |
| One active request per location | Two creates for the same location with different keys, concurrently; exactly one `201`, one `409 ACTIVE_REQUEST_EXISTS`. |
| Tenant isolation | Transition a request id from another tenant; expect `404` and no change. |
| Atomic audit | Force the audit insert to fail; the state must not change. |

## References

* [README](../../../README.md) — [Objective 3](../../../README.md#-project-objectives), [glossary](../../../README.md#-glossary) (SPF request lifecycle), [usage scenarios](../../../README.md#-usage--scenarios).
* [`SUB_MODULES.md`](../../../SUB_MODULES.md#group-6--requests-6-features-18-modules) — Features 30, 31, 33, 34 and their dependencies.
* [ADR-0001](ADR-0001-jwt-authentication.md) — JWT authentication and token claims (`sub`, `role`, `tenant_id`).
