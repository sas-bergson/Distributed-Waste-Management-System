# Runbook: realtime service

**Author:** MALOUM BRICE HAROLD (Feature 36, DOC role) · **Status:** proposal · **Last updated:** 2026-12-13

**Purpose:** check the health of the `realtime` service and recover from the
common failures.

!!! warning "Status: proposal"
    Metric names and commands below describe the intended implementation of
    Features 36 and 37 ([ADR-0003](../architecture/adr/0003-realtime-websocket-hub.md)).
    Update this page in the implementation pull request and verify every
    command before use.

## Before you start

- Access to the running stack (`docker compose` locally, or the cluster).
- The service listens on its internal port (`8004` by default) and is reached
  by clients through the gateway at `/api/v1/realtime/ws`.

## Check health

```bash
curl -s http://localhost:8004/healthz
# liveness, expected: {"status":"ok","service":"realtime"}

curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8004/readyz
# readiness: 200 when Redis and the issuer keys are reachable, otherwise 503
```

`/healthz` only says that the process is running; it stays `200` during a Redis
outage so that the orchestrator does not restart a healthy process. `/readyz`
is the one that reports Redis. If `/healthz` answers but clients cannot
connect, check `/readyz`, the gateway upgrade path and Redis.

## Symptoms and recovery

| Symptom | Likely cause | Recovery |
|---|---|---|
| Clients cannot get a ticket (`503`) | Redis unavailable. | Restore Redis. Existing connections keep working; new ones wait. |
| Handshake `401` for everyone | JWKS unreachable or issuer/audience mismatch. | Check `AUTH_JWKS_URL`, `JWT_ISSUER`, `JWT_AUDIENCE` against the gateway. |
| Handshake `403` | Origin not allowed. | Review `CORS_ALLOWED_ORIGINS`. |
| Many `4408` closes | Clients too slow, or an event burst. | Check client behaviour first; raise `REALTIME_SEND_BUFFER_BYTES` only with evidence. |
| Many `4429` closes | A client is spamming messages. | Identify the user from the logs; keep the limit. |
| Clients resync constantly (`resync_required`) | Retention window too small for the outage lengths. | Review `REALTIME_REPLAY_MAX_EVENTS` and `REALTIME_REPLAY_WINDOW_SECONDS`. |
| Events delivered on one replica only | A replica is not reading the stream. | Restart that replica; clients resume with `resume_from`. |

## Deployments

Replicas are stateless: a replica being replaced closes its connections with
code `1001` and clients reconnect to another replica and resume. Roll replicas
one at a time and confirm the connection count recovers before continuing.

## Metrics to watch (planned)

Number of open connections, handshake failures by status, messages in and out,
send-buffer closes, stream lag per tenant. Names to be fixed by the
implementation and added to the Prometheus configuration (Feature 4).

## Related

- [Event protocol reference](../realtime/reference/event-protocol.md)
- [Connect from a client](../realtime/guides/connect-from-a-client.md)
