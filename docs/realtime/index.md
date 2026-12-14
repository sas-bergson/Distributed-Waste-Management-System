# Realtime service

**Author:** MALOUM BRICE HAROLD (Feature 36, DOC role) · **Status:** proposal · **Last updated:** 2026-12-13

The `realtime` service pushes live changes to connected clients so the map and
the SPF request queue update without a page refresh (Objective 3).

!!! warning "Status: proposal"
    The design on these pages is a **proposal** described in
    [ADR-0003](../architecture/adr/0003-realtime-websocket-hub.md). It becomes
    the reference only once that ADR is accepted and the implementation of
    Features 36 and 37 is merged. Values marked *provisional* are not measured.

## Scope

| Feature | Responsibility | Pages |
|---|---|---|
| **36 — WebSocket hub** | Connection endpoint, authentication, subscriptions, delivery to connected clients, health check. | [Event protocol](reference/event-protocol.md) |
| **37 — Redis fan-out and replay** | Stream backplane between replicas, replay after reconnection. | [Event protocol](reference/event-protocol.md#resuming-after-a-disconnection) |
| Client usage | How a dashboard or reporter app connects and reconnects. | [Connect from a client](guides/connect-from-a-client.md) |
| Operations | Health, symptoms and recovery. | [Realtime runbook](../runbooks/realtime.md) |

## How it fits

![Flow diagram: clients reach the realtime service through the gateway; the locations and requests services publish events to Redis, which the realtime service also uses for tickets and event streams.](assets/realtime-overview.png)

*Diagram source (Mermaid): [realtime-overview.mmd](assets/realtime-overview.mmd).*

- Producers (`locations`, `requests`) publish events; `realtime` only delivers
  them. See the open question about producers in the ADR.
- `realtime` never reads another service's database.

## Related

- [ADR-0003: Realtime channel](../architecture/adr/0003-realtime-websocket-hub.md)
- [Documentation contribution policy](../CONTRIBUTING-docs.md)
