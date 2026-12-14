# Connect to the realtime channel from a client

**Author:** MALOUM BRICE HAROLD (Feature 36, DOC role) · **Status:** proposal · **Last updated:** 2026-12-13

**Purpose:** open an authenticated WebSocket from the dashboard or the reporter
app, receive live changes, and recover cleanly from a lost connection.

!!! warning "Status: proposal"
    This guide follows the proposed protocol in
    [ADR-0003](../../architecture/adr/0003-realtime-websocket-hub.md). Commands
    and URLs are illustrative until Features 36 and 37 are merged; check them
    against the running service before relying on them.

## Before you start

- You have a valid access token from the login endpoint (Feature 12).
- The gateway and the `realtime` service are running (`docker compose up`).
- Your page is served from an origin listed in `CORS_ALLOWED_ORIGINS`.

## Steps

1. **Ask for a ticket.** A browser cannot send an `Authorization` header when it
   opens a WebSocket, so exchange the access token for a short-lived ticket
   first.
2. **Open the socket** with the ticket in the query string. A ticket works once
   and expires after 30 seconds.
3. **Subscribe** to the topics you need.
4. **Handle events**, ignore duplicates, and remember the last position.
5. **Reconnect** with a fresh ticket when the socket closes.

```ts
// Minimal example. <API_BASE_URL> and <ACCESS_TOKEN> are placeholders.
async function connect(lastStreamId?: string) {
  const res = await fetch("<API_BASE_URL>/api/v1/realtime/tickets", {
    method: "POST",
    headers: { Authorization: "Bearer <ACCESS_TOKEN>" },
  });
  if (!res.ok) throw new Error(`ticket request failed: ${res.status}`);
  const { ticket } = await res.json();

  const ws = new WebSocket(`wss://<HOST>/api/v1/realtime/ws?ticket=${encodeURIComponent(ticket)}`);

  ws.onopen = () => {
    ws.send(JSON.stringify({
      v: 1, type: "subscribe", request_id: "r1",
      topics: ["waste_reports", "spf_requests"],
      ...(lastStreamId ? { resume_from: lastStreamId } : {}),
    }));
  };

  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.type === "event") {
      // 1. skip if msg.event_id was already processed
      // 2. skip if msg.version <= the version you hold for msg.entity_id
      // 3. update the UI, then remember msg.stream_id
    } else if (msg.type === "resync_required") {
      // reload the state through the REST API, then subscribe without resume_from
    } else if (msg.type === "auth.expiring") {
      // send { type: "auth.renew", access_token: <fresh token> }
    }
  };

  ws.onclose = (e) => {
    if (e.code === 4403) return;        // not allowed: do not retry
    // otherwise retry with exponential backoff and jitter (see the protocol page)
  };
}
```

## Verify

- After `subscribe` you receive a `subscribed` message.
- Create or update a waste report from another session in the same district:
  an `event` with the same `entity_id` arrives within seconds, without a refresh.
- A user of another district does **not** receive that event.

## Troubleshoot

| Symptom | Likely cause | What to do |
|---|---|---|
| Handshake fails with `401` | Ticket expired (30 s), reused, or the access token had expired when you asked for it. | Request a new ticket immediately before connecting. |
| Handshake fails with `403` | Origin is not in `CORS_ALLOWED_ORIGINS`. | Add your dev origin to the allow-list. |
| Closed with `4401` | Session reached the access token expiry. | Renew with `auth.renew` before expiry or reconnect with a new ticket. |
| `error: forbidden_topic` | The topic belongs to another district or role. | Subscribe only to topics for your own role. |
| Duplicate events after reconnect | Replay delivers at least once. | Deduplicate by `event_id` and `version`. |
| `resync_required` | You were offline longer than the retention window. | Reload through the REST API, then subscribe again. |

## Related

- [Event protocol reference](../reference/event-protocol.md)
- [Realtime runbook](../../runbooks/realtime.md)
