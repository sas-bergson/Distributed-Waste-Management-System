# ADR-0003: Realtime channel — WebSocket hub, authentication and event delivery

- **Status:** Proposed (draft for review; nothing here is agreed until the Feature 36/37 owners and the gateway/auth owners have commented)
- **Date:** 2026-12-12
- **Objective:** 3
- **Features:** 36 (WebSocket hub), 37 (Redis fan-out and replay)
- **Author:** MALOUM BRICE HAROLD — Software Engineering, ICT University (4th-year Bachelor) · GitHub: [Kernel-X0](https://github.com/Kernel-X0) · Student ID: ICTU20251263
- **Module:** Feature 36, role DOC. Claim: [Discussion #286](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/286). Design discussion: [#288](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/288)
- **Number:** `0003` is provisional. ADR-0001 (authentication) and ADR-0002 (vector tiles) are referenced in open pull requests but are not on `main` yet; renumber on merge.
- **Related:** [WebSocket API contract proposal (PR #193)](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/193), [JWT login and refresh, earlier draft (PR #98, closed 13 Dec); reference: PR #284 and ADR-0001](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/98), [Who publishes location events? (Discussion #196)](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/196), [No machine login for background services (issue #250)](https://github.com/sas-bergson/Distributed-Waste-Management-System/issues/250)

## Context

Objective 3 requires that new reports, edits and SPF request status changes
appear on connected clients **without a page refresh**. The repository
documents currently leave the design of this channel open, and they disagree
with each other:

| Question | What the documents say today |
|---|---|
| Transport | README: "WebSocket (Socket.IO / ws) **or** Server-Sent Events". CONTRIBUTING: Node + `ws`, "`socket.io` (if chosen)". Catalogue: "WebSocket hub". |
| Path of a client | The README sequence shows both `client ⇄ gateway (HTTPS + WS)` and `realtime ⇄ client` directly. `.env.example` has `REALTIME_SERVICE_URL=http://realtime:8004` (gateway → realtime) and `VITE_REALTIME_URL=ws://localhost:8081` (browser → ?), two different ports. |
| Authentication | `.env.example` configures a shared `JWT_SECRET` with `HS256` and 60-minute tokens. The authentication work (PR #98, an earlier draft closed on 13 Dec; Feature 12 is now implemented by its owner and documented in PR #284) issues **RS256** tokens published through JWKS, with `iss` and `aud` claims, and ADR-0001 states 15-minute access tokens. |
| Event source | The README diagram draws `locations → realtime`, `map → realtime` and `requests → realtime`. Discussion #196 reports that **no service publishes events yet** and no event schema exists under `docs/api/`. |
| Redis role | CONTRIBUTING: "Pub/Sub backplane". Feature 37 requires **replay** after a reconnect, which plain Pub/Sub cannot provide. |
| Stickiness | The catalogue marks Feature 36 as `M-sticky`; the Kubernetes manifests (PR #28) use `sessionAffinity: ClientIP`. |

Constraints that any solution must respect:

1. A browser `WebSocket` **cannot set an `Authorization` header** on the
   handshake.
2. Services must not read each other's databases (CONTRIBUTING). Identity
   comes from the token only.
3. Tenant isolation (municipality / district) must hold on the live channel
   exactly as it does on the REST API (Feature 17).
4. Realtime must stay available when a replica is replaced during a deployment
   (Feature 37 and the Kubernetes milestone).

## Decision

The following decisions are **proposed**. Items that depend on another team are
marked **[needs confirmation]**.

### D1 — Transport: plain WebSocket (RFC 6455) with the `ws` library

- Use a plain WebSocket endpoint with JSON text frames. Do **not** use
  Socket.IO and do not offer SSE in the first version.
- The protocol is documented once, in the
  [event protocol reference](../../realtime/reference/event-protocol.md), so
  that tests, the dashboard and the reporter app implement the same contract.

### D2 — Topology: clients connect through the gateway; realtime validates the token itself

- Public URL: `wss://<host>/api/v1/realtime/ws`, under the same `/api/v1` prefix as the authentication endpoints (PR #98 draft, PR #284) and as the ticket endpoint below. The gateway proxies the upgrade to the
  `realtime` service on its internal port (`8004`). The `8081` value in
  `.env.example` is dropped. **[needs confirmation: gateway owner]**
- The gateway applies the `Origin` allow-list and connection rate limiting.
- The `realtime` service **does not trust the gateway for identity**: it
  verifies every ticket and token itself (zero-trust, as in ADR-0001).
- `GET /healthz` is served by the `realtime` service as required by
  CONTRIBUTING (every service exposes it). It is a **liveness** check and does
  not depend on Redis. `GET /readyz` is a **readiness** check that reports
  whether Redis and the token issuer's keys are reachable (see the protocol
  page). The handshake contract of PR #193 only defines `/healthz`;
  `/readyz` is an addition proposed here.

![Sequence diagram of the connection: the browser requests a ticket, the realtime service verifies the token and stores the ticket in Redis, the browser opens the WebSocket through the gateway, subscribes, and receives events.](../../realtime/assets/connection-sequence.png)

*Diagram source (Mermaid): [connection-sequence.mmd](../../realtime/assets/connection-sequence.mmd).*

### D3 — Authentication: short-lived single-use ticket

1. The client calls `POST /api/v1/realtime/tickets` with its normal
   `Authorization: Bearer <access token>`.
2. The service verifies the token like every other service (RS256 via JWKS,
   `iss = dwms-auth-service`, `aud = dwms-microservices`, the values of the earlier draft PR #98, now documented in PR #284 (the implementation of 12/IMP is not published yet); the JWKS is served by the gateway at `/.well-known/jwks.json`). The service reads both values from configuration, so the final choice changes no code and stores an opaque
   random ticket (at least 256 bits) in Redis with a **30-second** lifetime,
   bound to the user, role and allowed tenants.
3. The client opens `wss://<host>/api/v1/realtime/ws?ticket=<ticket>`. The ticket is consumed
   atomically (`GETDEL`), so it cannot be replayed. Because it is single-use and
   expires in seconds, it is acceptable in the URL even if a proxy logs it.
4. The connection lives no longer than the access token it was created from.
   About 60 seconds before expiry the server sends `auth.expiring`; the client
   answers with `auth.renew` carrying a fresh access token. Otherwise the
   server closes with code `4401` and the client reconnects with a new ticket.

The `JWT_SECRET` / `HS256` variables in `.env.example` must **not** be used by
this service. **[needs confirmation: authentication owner — align
`.env.example` with PR #98 and the 15 versus 60 minute token lifetime]**

### D4 — Tenant isolation is enforced by the server

- The set of tenants a connection may read comes from the ticket, never from
  the client. A client may only **narrow** its view.
- Every topic is implicitly prefixed with the tenant (`tenant:<id>:`). A
  subscription outside the allowed set is rejected with the error code
  `forbidden_topic`; the connection stays open.
- The exact claim names for tenant and role are **not decided**: PR #174 and
  ADR-0001 use different role names (issue #197). **[needs confirmation:
  authentication and RBAC owners]**

### D5 — Delivery guarantees

- **At-least-once** delivery. Every event carries a globally unique
  `event_id` and a per-entity `version`. A client discards an event whose
  `event_id` it has seen or whose `version` is not higher than the one it holds.
- Ordering is guaranteed per entity (through `version`), not across entities or
  topics.
- After a disconnection the client resumes with the `stream_id` of the last
  event it processed (`event_id` is only used to discard duplicates). If the server still holds it, missed events are replayed in order.
  Otherwise the server sends `resync_required` and the client reloads the
  current state through the REST API and then resumes.
- This matches the event shape proposed in Discussion #196
  (`event_id`, per-report `version`, `occurred_at`, `tenant_id`).

### D6 — Backplane: Redis Streams (Feature 37), not plain Pub/Sub

- Events are appended to a Redis **Stream** per tenant. Every `realtime`
  replica reads the streams and delivers to its own connections, so any replica
  can serve any client and **session affinity is no longer required**.
- Retention is bounded (provisional: 10 000 events or 10 minutes per tenant;
  to be tuned with the load tests of Feature 51).
- Plain Pub/Sub is rejected because it cannot satisfy replay.
- Kafka is out of scope for this project size; it would be a new component to
  operate for no requirement we have.

**Scope split.** Feature 36 delivers the connection, authentication,
subscription and local delivery (a single replica, in memory). Feature 37 adds
the stream backplane, cross-replica fan-out and replay. The protocol is
identical in both, so the clients do not change.

### D7 — Who publishes events

Producers (`locations`, `requests`) write an event to the stream in the same
transaction that commits the change, through a transactional outbox, as
proposed in Discussion #196. **This ADR does not decide the outbox**; it only
fixes the event envelope the realtime service consumes. Until producers exist,
a development publisher script feeds the stream so that Features 36, 37 and 41
can be built and tested. **[needs confirmation: Features 18 and 30 owners]**

### D8 — Operational limits (provisional values)

All numeric values below are starting points, not measurements. They are
configurable (see the
[configuration table](../../realtime/reference/event-protocol.md#configuration))
and must be validated by the load tests of Feature 51.

| Limit | Value |
|---|---|
| Ticket lifetime | 30 s |
| Server heartbeat (WebSocket ping) | every 25 s, close if no pong within 10 s |
| Connections per user | 5 |
| Subscriptions per connection | 20 |
| Client message size | 4 KiB |
| Client messages per second | 20 |
| Server send buffer per connection | 1 MiB (slow consumer is closed) |

## Threat model

Assets: the live data of each tenant (report locations, SPF request status),
the availability of the channel, and the user's credentials. Attackers
considered: an unauthenticated internet client, an authenticated user of
another tenant, a malicious web page visited by a legitimate user, and a
misbehaving or compromised client.

| Threat | Mitigation in this design | Residual risk |
|---|---|---|
| Reading another tenant's events | Tenant set comes from the server-side ticket; per-tenant streams; `forbidden_topic` on any other topic; dedicated leak tests (scenario 5). | A bug in topic parsing. Covered by Feature 17 tests. |
| Cross-site WebSocket hijacking | `Origin` allow-list at the handshake; no cookie authentication; ticket needed. | A permissive allow-list in production. |
| Ticket theft or replay | 256-bit random value, 30 s lifetime, single use (`GETDEL`), bound to the user. | An attacker who obtains a ticket within 30 s *and* uses it first. TLS is mandatory. |
| Token leakage in logs | Only the short-lived ticket appears in the URL; the access token is sent in a header or in an `auth.renew` message. Logs must never record message bodies. | Intermediaries that log full URLs keep an already-consumed ticket. |
| Stolen or revoked account stays connected | Session ends at access-token expiry; `auth.renew` revalidates. A revoked refresh family stops renewals. | Up to one access-token lifetime of exposure. |
| Resource exhaustion (many connections, slow readers, floods) | Per-user connection limit, message size and rate limits, bounded send buffer, handshake rate limiting at the gateway. | Distributed attacks need infrastructure-level protection. |
| Forged events | Clients cannot publish. Only services with access to the Redis streams can; Redis must not be exposed outside the cluster network and must require authentication outside local development. | A compromised internal service can write any event. |
| Ticket store outage | New connections fail closed (`503`); existing ones continue. | Reduced availability. |
| Replay used to read old data | Replay is limited to the retention window and filtered by the same tenant set as live delivery. | None known. |

## Consequences

**Positive**

- One documented protocol that Features 36, 37, 40 and 41 and their tests can
  rely on.
- Browser authentication works without custom headers and without exposing the
  access token in a URL.
- Replicas are interchangeable, so rolling deployments and the Kubernetes
  milestone do not depend on `ClientIP` affinity (unreliable behind the
  gateway, where every client appears with the gateway address).
- Tenant isolation on the live channel is testable (Feature 17).

**Negative / costs**

- Two steps to connect (ticket, then upgrade) instead of one.
- The ticket endpoint adds a dependency on Redis availability for **new**
  connections. Existing connections keep working if only the ticket store is
  unavailable.
- Redis Streams add memory use and a retention policy to tune.
- Writing a custom protocol means documenting it carefully; unlike Socket.IO,
  reconnection and heartbeats are our own code.

**Deviations from other documents (to be reconciled in the same pull
requests)**

- `SUB_MODULES.md` marks Feature 36 as `M-sticky`; this ADR proposes `M`
  (stateless replicas) and keeps affinity as an optional optimisation only.
- `.env.example`: remove `VITE_REALTIME_URL=ws://localhost:8081`, point it at
  the gateway, and add the variables listed in the reference.
- README and architecture diagram: show the WebSocket path through the gateway
  and the stream between the producers and `realtime`.

**Open questions**

1. Gateway: can the Fastify gateway proxy WebSocket upgrades, and who owns it?
2. Authentication: names of the tenant and role claims; lifetime of access
   tokens (15 or 60 minutes); machine identity for background services
   (issue #250). The `iss` / `aud` values are settled: `dwms-auth-service` /
   `dwms-microservices` (PR #284 after its update of 13 Dec, same as the earlier draft PR #98). Re-check them when the 12/IMP pull request appears.
3. Producers: who writes the first events, and in which format? (Discussion
   #196.)
4. Which URL prefix is final? The earlier draft PR #98 and PR #284 use `/api/v1/...`; the tenant-guard
   test in PR #264 uses `/v1/api/realtime/ws`. This ADR follows `/api/v1`.
5. Should SSE be added later as a fallback for networks that block WebSockets?

## Alternatives considered

| Option | Why not |
|---|---|
| **Socket.IO** | Own protocol on top of WebSocket; harder to specify in a contract, to test with plain clients, and an extra dependency. Its built-in rooms and reconnection are replaced here by a small documented protocol. |
| **Server-Sent Events** | One-way: subscriptions would need a separate REST call per change, and it also cannot send an `Authorization` header from `EventSource`. Kept as a possible future fallback. |
| **Polling `GET /reports?updated_since=`** | Already the interim mechanism for analytics (Discussion #196). Too slow and too costly for a live map with many operators. |
| **Access token in the query string** | Long-lived credential in URLs and proxy logs. |
| **Access token in `Sec-WebSocket-Protocol`** | Works in browsers, but misuses a header meant for sub-protocol negotiation and the token still ends up in logs on some proxies. Ticket is cleaner. |
| **Cookie-based authentication** | Introduces CSRF and cross-site WebSocket hijacking risks that the bearer-token design avoids. |
| **Redis Pub/Sub only** | No replay; a reconnecting client silently misses events. |
| **Kafka** | Operational weight not justified by the requirements. |
| **Clients connect to `realtime` directly** | Splits Origin checks, rate limiting and TLS handling away from the gateway. |

## Approach and justification

This section explains how the proposal was produced, so a reviewer can check
the reasoning and not only the result.

### Method

1. **Inventory of the evidence.** I read the whole repository documentation on
   `main` (README, CONTRIBUTING, CODE_OF_CONDUCT, `SUB_MODULES.md`,
   `.env.example`, the pull request template and the new `docs/` policy), then
   the open pull requests and Discussions that touch the realtime channel
   (#28, #98, #174, #193, #196, #197, #230, #250). Statements in this ADR about
   other teams' work come from those sources and are linked; where a source is
   missing the point is marked **[needs confirmation]**.
2. **Contradiction analysis.** I listed where the documents disagree
   (transport, client path, authentication, event source, Redis role,
   stickiness). Each disagreement became one decision (D1 to D7) so that no
   open question is left implicit.
3. **Constraint-first design.** I started from constraints that are not
   negotiable: a browser WebSocket cannot send an `Authorization` header;
   services must not read each other's databases; tenant isolation must hold
   on the live channel; a replica can be replaced during a deployment. A
   decision is accepted only if it satisfies all four.
4. **Alternatives and threat model.** For every decision at least one
   alternative is recorded with the reason it was rejected, and the threats
   against the chosen design are listed with their residual risk.
5. **Testability.** The protocol page ends with 17 acceptance scenarios, so the
   TEST role can derive tests without interpreting prose.

### Why these choices

| Decision | Main reason |
|---|---|
| Plain WebSocket, no Socket.IO | The contract has to be specified once and tested with any client; a proprietary layer makes that harder and adds a dependency. |
| Ticket authentication | It is the only option that avoids a long-lived credential in a URL, avoids cookies (CSRF and hijacking) and works with browser WebSockets. |
| Server-side tenant set | A client-supplied tenant identifier would make isolation depend on client honesty. |
| Redis Streams | Feature 37 requires replay; Pub/Sub cannot provide it, and streams make replicas interchangeable. |
| Documentation as a proposal | Other teams own the gateway, authentication and event producers. Presenting open points as decisions would be wrong. |

### Verification performed

- `mkdocs build --strict` (the command used by the repository's `docs` workflow)
  completes without warnings.
- Diagrams were validated with the Mermaid parser and are committed as images
  with their sources, because some viewers do not render Mermaid.
- All identifiers, tokens and URLs in examples are fictional placeholders.

### Not verified (honest limits)

- No implementation exists yet, so no behaviour described here has been run.
- The numeric limits are starting values, not measurements.
- Claim names, gateway support for WebSocket proxying and the event producers
  depend on other teams and are open questions above.

### AI assistance disclosure

An AI assistant was used as a drafting aid, as the project's AI disclosure rule
requires to state. The author checked the content against the repository
documents and pull requests, ran the strict documentation build, and is
responsible for it.
