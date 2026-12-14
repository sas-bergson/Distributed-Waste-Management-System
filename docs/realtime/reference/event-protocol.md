# Realtime event protocol (Features 36 and 37)

**Author:** MALOUM BRICE HAROLD (Feature 36, DOC role) · **Status:** proposal · **Last updated:** 2026-12-13

**Service:** `realtime` · **Status:** proposed, version `1` · **Decision record:**
[ADR-0003](../../architecture/adr/0003-realtime-websocket-hub.md)

This page is the wire contract between the `realtime` service and its clients.
HTTP endpoints can be described in OpenAPI; the WebSocket messages cannot, so
they are specified here. The HTTP handshake contract is proposed in
[PR #193](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/193).

## Endpoints

| Method and path | Purpose | Authentication |
|---|---|---|
| `POST /api/v1/realtime/tickets` | Obtain a single-use connection ticket. | `Authorization: Bearer <access token>` |
| `GET /api/v1/realtime/ws?ticket=<ticket>` | Upgrade to a WebSocket. | The ticket |
| `GET /healthz` | Liveness: `200 {"status":"ok","service":"realtime"}` while the process runs. It does not depend on Redis, so an orchestrator does not restart a healthy process because of an outage elsewhere. | None |
| `GET /readyz` | Readiness: `200 {"status":"ready"}` when Redis (tickets and streams) and the key set of the token issuer are reachable, otherwise `503 {"status":"not_ready","missing":["redis"]}`. An orchestrator stops routing traffic to a replica that is not ready, without restarting it. | None |

### Ticket response

```json
{ "ticket": "<opaque-256-bit-value>", "expires_in": 30 }
```

| Status | When |
|---|---|
| `201` | Ticket created. |
| `401` | Missing, invalid or expired access token. |
| `429` | Too many tickets requested. |
| `503` | The ticket store (Redis) is unavailable. |

### Handshake errors (before the upgrade)

`401` unknown, expired or already used ticket · `403` origin not allowed ·
`426` not a WebSocket upgrade request · `429` connection limit reached ·
`503` service not ready. After the `101` response only WebSocket close codes
exist (see [Close codes](#close-codes)).

## Message format

Every frame is a UTF-8 JSON text frame (a binary frame closes the connection with `4400`). Every
message has a `type` and the protocol version `v` (currently `1`).

### Server → client

| `type` | When | Fields |
|---|---|---|
| `hello` | Right after the upgrade. | `session_id`, `heartbeat_seconds`, `limits` (see [Configuration](#configuration)), `expires_at` |
| `subscribed` | A `subscribe` was accepted. | `topics`, `replayed` (number of replayed events) |
| `unsubscribed` | An `unsubscribe` was applied. | `topics` |
| `event` | A change happened. | [Event envelope](#event-envelope) |
| `auth.expiring` | About 60 s before the session ends. | `expires_at` |
| `resync_required` | Replay is impossible (see below). | `topic`, `reason` |
| `error` | A request was rejected; the connection stays open. | `code`, `message`, `request_id` |

### Client → server

| `type` | Purpose | Fields |
|---|---|---|
| `subscribe` | Start receiving topics. | `request_id`, `topics[]`, optional `resume_from` (a `stream_id`, the position of the last event you processed) |
| `unsubscribe` | Stop receiving topics. | `request_id`, `topics[]` |
| `auth.renew` | Extend the session with a fresh access token. | `request_id`, `access_token` |

Keep-alive uses standard WebSocket ping/pong frames (the browser answers
automatically); there is no application-level ping message.

### Topics

Topics are relative to the tenants the server allows for the connection; a
client never writes a tenant identifier.

| Topic | Carries |
|---|---|
| `waste_reports` | `waste_report.created`, `waste_report.updated` |
| `spf_requests` | `request.created`, `request.state_changed` for every request the user may see |
| `spf_requests/<request_id>` | Same events, one request only |

The event types are owned by the producing service. For SPF requests they
are the ones published by the Requests service (ADR-0004, PR #178:
`request.created`, `request.state_changed`). Other types follow the proposal in
[Discussion #196](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/196)
and the SPF lifecycle `REQUESTED → ASSIGNED → IN_PROGRESS → COLLECTED` (or
`REJECTED` / `CANCELLED`). The list will grow with the producers; unknown
event types must be ignored by clients.

### Event envelope

```json
{
  "v": 1,
  "type": "event",
  "topic": "spf_requests",
  "event_id": "0b7d9c1e-3f0a-4f0a-9d2e-5a1b2c3d4e5f",
  "stream_id": "1765526400000-0",
  "event_type": "request.state_changed",
  "entity_id": "7c0f3b20-0000-4000-8000-000000000001",
  "version": 4,
  "occurred_at": "2026-12-12T10:00:00Z",
  "tenant_id": "district-example",
  "data": { "state": "IN_PROGRESS" }
}
```

| Field | Meaning |
|---|---|
| `event_id` | UUID, unique for the event. Use it to discard duplicates. |
| `stream_id` | Position in the Redis stream. Use it as `resume_from` after a disconnection. |
| `entity_id`, `version` | The changed object and its per-object version. Discard an event whose `version` is not higher than the one you already hold. |
| `occurred_at` | Database time of the change, UTC. |
| `tenant_id` | Informational; the server has already filtered by it. |
| `data` | Event-specific payload. Its schema is owned by the producing service, and its field names match that service's REST schema (for example `state` for SPF requests, as in PR #178). |

All identifiers in the examples are fictional.

### Subscribe example

```json
{ "v": 1, "type": "subscribe", "request_id": "r1",
  "topics": ["waste_reports", "spf_requests"],
  "resume_from": "1765526399000-0" }
```

```json
{ "v": 1, "type": "subscribed",
  "topics": ["waste_reports", "spf_requests"], "replayed": 3 }
```

## Resuming after a disconnection

1. Keep the `stream_id` of the last event you **fully processed**.
2. Reconnect with a **new** ticket (the old one is single-use). Wait
   `min(30 s, 1 s × 2^attempt)` plus a random 0–1 s before each retry.
3. Send `subscribe` with `resume_from` set to that `stream_id`.
4. The server replays what you missed, in order, then continues live. Replay
   can contain events you already received: deduplicate by `event_id`.
5. If the position is older than the retention window the server answers with
   `resync_required`. Reload the current state through the REST API, then
   subscribe again without `resume_from`. To avoid losing changes made between
   the reload and the new subscription, subscribe first, buffer the events,
   load the list, then apply the buffer and ignore any event whose `version` is
   not higher than the one you already hold.

   Which REST call to reload with, per topic:

   | Topic | Reload with |
   |---|---|
   | `spf_requests` | The list operation of the Requests service, `GET /v1/api/requests` (proposed in PR #304, to be merged into the Requests contract of PR #178). |
   | `spf_requests/<request_id>` | `GET` of that request in the Requests service. |
   | `waste_reports` | The list operation of the Locations API (PR #95). |

## Close codes

| Code | Name | Meaning | Client action |
|---|---|---|---|
| 1000 | Normal | The client closed the connection. | None |
| 1001 | Going away | The server is shutting down (deployment). | Reconnect with backoff |
| 1013 | Try again later | The service is overloaded. | Reconnect with longer backoff |
| 4400 | Bad message | Invalid JSON, a binary frame, unknown `v`, or message too large. | Fix the client; do not retry blindly |
| 4401 | Unauthenticated | Session expired or token invalid. | Get a new ticket and reconnect |
| 4403 | Forbidden | The user lost the right to this channel. | Do not retry; show an error |
| 4408 | Slow consumer | The send buffer limit was exceeded. | Reconnect and resume |
| 4429 | Rate limited | Too many messages. | Back off, then reconnect |

### Error codes (`error` message)

`invalid_message`, `unknown_topic`, `forbidden_topic`, `too_many_subscriptions`,
`invalid_resume_position`, `renew_failed`.

For a topic scoped to one object (`spf_requests/<request_id>`) the server
answers `unknown_topic` both when the id does not exist and when it belongs to
another tenant, so that the answer does not reveal whether the object exists.
`forbidden_topic` is used for topics that exist for everyone but are not
allowed for the caller's role.

## Configuration

Provisional defaults; none has been validated by a load test yet. Variables
beginning `REALTIME_` are new and must be added to `.env.example` by the
implementation pull request.

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `REALTIME_PORT` | no | `8004` | Internal HTTP/WebSocket port. |
| `REALTIME_TICKET_TTL_SECONDS` | no | `30` | Lifetime of a connection ticket. |
| `REALTIME_HEARTBEAT_SECONDS` | no | `25` | Server ping interval; the pong timeout is 10 s. |
| `REALTIME_MAX_CONNECTIONS_PER_USER` | no | `5` | Concurrent connections for one user. |
| `REALTIME_MAX_SUBSCRIPTIONS` | no | `20` | Topics per connection. |
| `REALTIME_MAX_MESSAGE_BYTES` | no | `4096` | Largest accepted client message. |
| `REALTIME_MAX_MESSAGES_PER_SECOND` | no | `20` | Client message rate. |
| `REALTIME_SEND_BUFFER_BYTES` | no | `1048576` | Per-connection buffer before the client is closed. |
| `REALTIME_REPLAY_MAX_EVENTS` | no | `10000` | Stream length kept per tenant. |
| `REALTIME_REPLAY_WINDOW_SECONDS` | no | `600` | Maximum age of a replayable event. |
| `AUTH_JWKS_URL` | yes | none | Where to fetch the public keys of the token issuer (per Rostant87 on issue #291: `http://gateway:8080/.well-known/jwks.json`). |
| `JWT_ISSUER` | yes | `dwms-auth-service` | Expected `iss` claim. Value documented in PR #284 (Feature 12 reference); re-check against the 12/IMP implementation when it is published. |
| `JWT_AUDIENCE` | yes | `dwms-microservices` | Expected `aud` claim. Value documented in PR #284 (Feature 12 reference); re-check against the 12/IMP implementation when it is published. |
| `REDIS_URL` | yes | `redis://localhost:6379/0` | Ticket store and event streams. |
| `CORS_ALLOWED_ORIGINS` | yes | dev origins | Also used as the WebSocket `Origin` allow-list. |

## Acceptance scenarios (input for the TEST role)

Each scenario is written so it can become an automated test.

| # | Scenario | Expected |
|---|---|---|
| 1 | Connect without a ticket, with an unknown ticket, with an expired ticket. | `401` before the upgrade. |
| 2 | Use the same ticket twice. | The second attempt gets `401`. |
| 3 | Connect from an origin that is not allowed. | `403`. |
| 4 | Connect with a valid ticket. | `101`, then `hello` within 1 s. |
| 5 | Subscribe to `waste_reports` as a user of district A; an event for district B is published. | No `event` is delivered. |
| 6 | Subscribe to a topic the user may not read. | `error` with `forbidden_topic`; the connection stays open. |
| 7 | Publish an event for the user's district. | `event` delivered, same `event_id` and `version`. |
| 8 | Disconnect, publish 3 events, reconnect with `resume_from`. | The 3 events are replayed in order, then live events follow. |
| 9 | Reconnect with a position older than the retention window. | `resync_required`. |
| 10 | Let the session reach its expiry without `auth.renew`. | `auth.expiring`, then close `4401`. |
| 11 | Send `auth.renew` with a valid new access token. | The session continues. |
| 12 | Send invalid JSON, a binary frame, an unknown `v`, or a message above the size limit. | Close `4400`. |
| 13 | Open more connections than the per-user limit. | The excess connection gets `429`. |
| 14 | A client does not read while many events are published. | Close `4408`; other clients are unaffected. |
| 15 | Two `realtime` replicas; client on replica A, event consumed by replica B. | The client still receives it (Feature 37). |
| 16 | Stop one replica during a deployment. | Its clients get `1001` and resume on another replica without loss. |
| 17 | `GET /healthz`, and `GET /readyz` with and without Redis. | `/healthz` always `200` with `{"status":"ok","service":"realtime"}`; `/readyz` `200`, then `503` while Redis is down. |

## Known gaps

- The claim names for tenant and role in the access token are not final (see
  the ADR's open questions).
- No service publishes events yet; a development publisher is needed first.
- The limits and defaults above are provisional and unmeasured.
