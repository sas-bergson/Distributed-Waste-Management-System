# Feature 36: WebSocket Hub

## Author Identity

**Full Name:** FEUSTEU KENMOGNE JUNIOR ERWAN  
**Matricule:** `ICTU230234174`  
**GitHub:** [@KFJerwan](https://github.com/KFJerwan)  
**Group:** Group 7 — Realtime  
**Feature:** Feature 36 — WebSocket Hub  
**Objective:** Objective 3  
**Role:** IMP (Implementer)  
**Claim Discussion:** [Discussion #121](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/121)  
**Implementation PR:** [Pull Request #193](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/193)

---

## 1. Feature information

| Field | Details |
|---|---|
| Feature | Feature 36: WebSocket Hub |
| Objective | Objective 3: Realtime |
| Service | Realtime Service |
| Role | IMP (Implementer) |
| Status | Contract-first documentation |
| API version | 0.2.0 |

## 2. Purpose

The DWMS Realtime Service keeps connected users informed when information changes in the application.

For example, when a waste report is updated, a map item changes or an SPF request receives an update, connected clients should receive that information without having to refresh their pages.

Feature 36 provides this communication through a WebSocket hub.

Unlike a normal HTTP request, which usually ends after the server sends a response, a WebSocket connection stays open. This allows the client and server to exchange messages while the connection remains active.

The main responsibilities of Feature 36 are to:

- Establish and manage WebSocket connections.
- Authenticate clients before allowing them to connect.
- Check which tenant and topics a user is allowed to access.
- Handle subscription and unsubscription requests.
- Deliver authorised updates to connected clients.

This feature follows a **contract-first approach**. The API specification describes the expected behaviour before the complete server implementation is available.

## 3. Key terms

| Term | Meaning |
|---|---|
| API | A defined way for software components to communicate. |
| HTTP | The protocol commonly used for requests and responses between clients and servers. |
| WebSocket | A connection that stays open so the client and server can exchange messages. |
| JWT | A signed token used to authenticate a user. |
| Ticket | A temporary, single-use value used to open a WebSocket connection. |
| Tenant | An organisation or group whose data must remain separate from other organisations. |
| Redis | A data service used by Feature 37 to distribute events between realtime service instances. |
| Endpoint | An API address used to perform a particular operation. |
| Handshake | The initial exchange that upgrades an HTTP request into a WebSocket connection. |

## 4. How Feature 36 fits into DWMS

Feature 36 works with other parts of the DWMS platform. It does not own user identity or business records.

Its main dependencies are:

**Feature 12: Identity Service**

Provides the identity service used to validate access tokens and establish the user's identity.

**Feature 37: Redis Fan-out and Replay**

Distributes event messages between realtime service instances and supports event replay.

**Business services**

Remain responsible for their own records and databases. For example, the service responsible for waste reports remains the owner of those records.

The following diagram shows the expected relationship between these components.

```mermaid
flowchart TD
    Client[DWMS Client]
    Gateway[API Gateway]
    Hub[Feature 36: WebSocket Hub]
    Identity[Feature 12: Identity Provider]
    Redis[Feature 37: Redis Fan-out and Replay]
    Business[DWMS Business Services]
    Database[(Business Databases)]

    Client --> Gateway
    Gateway --> Hub
    Hub --> Identity
    Business --> Database
    Business --> Redis
    Redis --> Hub
    Hub --> Client
```

When business information changes, the responsible business service produces an event. Feature 37 distributes that event through Redis.

Feature 36 receives the event, checks the relevant subscriptions and delivers the update to authorised clients.

Redis is not the main database for waste reports or other business records. Those records remain under the responsibility of their respective business services.

## 5. WebSocket connection process

A client must be authenticated before it can establish a WebSocket connection.

The API uses a two-step process to achieve this.

### Step 1: Request a connection ticket

The client sends an HTTP POST request to:

`/api/v1/realtime/tickets`

The request includes a valid Feature 12 access token in the Authorization header.

The service validates the token and checks the user's tenant membership.

If the request is accepted, the service returns a temporary connection ticket.

Example response:

```json
{
  "ticket": "example_one_time_ticket_123456789",
  "expires_in": 30
}
```

The proposed default ticket lifetime is 30 seconds.

The ticket is single-use. It should not be shared or written into application logs.

### Step 2: Open the WebSocket connection

The client uses the ticket to connect to:

`/api/v1/realtime/ws?ticket=YOUR_TICKET`

The WebSocket client library handles the required upgrade headers.

The server checks that the ticket is valid, has not expired and has not already been used.

If the checks succeed, the server responds with HTTP `101 Switching Protocols`. This means the WebSocket connection has been established.

After connecting, the client can send subscription and unsubscription messages.

Every subscription must be checked against the user's permissions. A client must not be able to access another tenant's information simply by sending a different tenant identifier.

Tenant identity must be obtained from verified authentication claims and server-side membership information.

## 6. API reference

The complete API contract is maintained in:

`docs/api/realtime.yaml`

It uses OpenAPI 3.1.0 to describe the expected endpoints, requests, responses, authentication requirements and error conditions.

### 6.1 Create a connection ticket

**Method:** `POST`  
**Endpoint:** `/api/v1/realtime/tickets`  
**Purpose:** Exchange a valid access token for a temporary WebSocket ticket.  
**Authentication:** Bearer JWT from Feature 12.

| Status | Meaning |
|---|---|
| 201 | Ticket created successfully. |
| 401 | Access token is missing, invalid or expired. |
| 403 | User has no permitted DWMS tenant membership. |
| 429 | Ticket request limit exceeded. |
| 503 | Ticket storage or required identity service is unavailable. |

### 6.2 Open a WebSocket connection

**Method:** `GET`  
**Endpoint:** `/api/v1/realtime/ws`  
**Purpose:** Establish an authenticated WebSocket connection using the ticket.  
**Authentication:** Single-use connection ticket.

| Status | Meaning |
|---|---|
| 101 | WebSocket connection established. |
| 400 | Ticket is missing or the handshake is malformed. |
| 401 | Ticket is invalid, expired or already used. |
| 403 | Connection or origin is not allowed. |
| 426 | WebSocket upgrade was not requested. |
| 429 | Connection or rate limit exceeded. |
| 503 | Realtime service is not ready. |

### 6.3 Check service health

**Method:** `GET`  
**Endpoint:** `/healthz`

This endpoint checks whether the realtime process is running.

Example response:

```json
{
  "status": "ok",
  "service": "realtime"
}
```

A temporary Redis or dependency problem should not, by itself, make this liveness check fail.

### 6.4 Check service readiness

**Method:** `GET`  
**Endpoint:** `/readyz`

This endpoint checks whether the service is ready to accept new traffic.

Example successful response:

```json
{
  "status": "ready"
}
```

If a required dependency is unavailable, the service can return:

```json
{
  "status": "not_ready",
  "missing": [
    "redis"
  ]
}
```

The platform can use this response to avoid sending new connections to an instance that is not ready.

### 6.5 Interactive API specification

The complete OpenAPI contract is displayed below. It provides the detailed request and response definitions for each documented endpoint.

<swagger-ui src="../../api/realtime.yaml"/>

## 7. Data handled by Feature 36

Feature 36 focuses on connection management rather than storing business records.

The main data involved in the connection process is the connection ticket.

### Connection ticket

A connection ticket is a temporary value associated with an authenticated user. The service resolves the user's tenant memberships on the server side.

The API defines the following response fields:

| Field | Type | Description |
|---|---|---|
| `ticket` | String | Opaque, single-use connection ticket. |
| `expires_in` | Integer | Ticket lifetime in seconds. |

The ticket must be protected because anyone who obtains a valid unused ticket could attempt to use it.

The exact ticket storage implementation is not yet defined in the API contract.

### Business events

Events such as waste report updates, map changes and SPF request changes belong to their respective business services.

Feature 37 handles the distribution and replay of event envelopes through Redis. Feature 36 receives those events and manages their delivery to authorised connections.

## 8. Proposed class design

The following diagram illustrates one possible way to organise the service responsibilities.

It is a proposed design based on the API contract. It does not represent verified classes already implemented in the repository.

```mermaid
classDiagram
    class RealtimeHub {
        +connect(ticket)
        +disconnect(connectionId)
        +subscribe(connectionId, topic)
        +unsubscribe(connectionId, topic)
        +deliver(event)
    }

    class TicketService {
        +createTicket(accessToken)
        +validateTicket(ticket)
        +consumeTicket(ticket)
    }

    class IdentityProvider {
        +validateAccessToken(token)
        +resolveMemberships(user)
    }

    class TicketStore {
        +save(ticket)
        +find(ticket)
        +delete(ticket)
    }

    class SubscriptionManager {
        +subscribe(user, topic)
        +unsubscribe(user, topic)
        +checkPermission(user, topic)
    }

    class EventConsumer {
        +receiveEvent(event)
        +forwardEvent(event)
    }

    RealtimeHub --> TicketService
    TicketService --> IdentityProvider
    TicketService --> TicketStore
    RealtimeHub --> SubscriptionManager
    RealtimeHub --> EventConsumer
```

The proposed responsibilities are:

| Component | Responsibility |
|---|---|
| `RealtimeHub` | Manages active WebSocket connections. |
| `TicketService` | Creates, validates and consumes connection tickets. |
| `IdentityProvider` | Represents the integration with Feature 12. |
| `TicketStore` | Represents temporary ticket storage. |
| `SubscriptionManager` | Manages subscriptions and permission checks. |
| `EventConsumer` | Receives events distributed through Feature 37. |

The final class structure may change during implementation and integration.

## 9. Configuration and deployment

The Feature 36 definition provides the following deployment information:

| Setting | Value |
|---|---|
| Container | PS realtime |
| Deployment strategy | M-sticky |
| Session affinity | Required |
| Identity dependency | Feature 12 |
| Event distribution | Feature 37 |

Session affinity means that a client should continue reaching the same realtime instance during its connection.

This matters because a WebSocket connection remains open. The deployment platform must support long-lived connections and route them correctly.

The final environment variable names, port settings and ticket-store configuration have not yet been defined in the API contract. They should be documented when the implementation establishes them.

## 10. Errors and expected behaviour

The API uses HTTP status codes to explain whether an operation succeeded or failed.

For example, a `401` response means the client needs valid authentication or a new ticket. A `429` response means the client should respect the rate limit before trying again.

The currently documented machine-readable error codes include:

| Code | Meaning |
|---|---|
| `UNAUTHENTICATED` | A valid access token is required. |
| `INVALID_TICKET` | The ticket cannot be used. |

Other error responses follow the shared `ErrorResponse` schema, which contains a `code` and a `message`.

The implementation should keep error messages understandable and avoid exposing internal secrets or sensitive service information.

## 11. Validation and local documentation build

At the current contract-first stage, the API specification can be validated independently of a running WebSocket server.

### Validate the OpenAPI contract

From the repository root, run this command in PowerShell:

```powershell
npx.cmd --yes @redocly/cli lint --config .redocly.yaml docs/api/realtime.yaml
```

A successful validation should display:

```text
Woohoo! Your API description is valid.
```

This confirms that the API description passes the configured Redocly checks. It does not confirm that the WebSocket server or its endpoints are already running.

### Build the documentation

Once the documentation dependencies are installed, run:

```powershell
python -m mkdocs build --strict
```

This checks whether the documentation site can be generated without warnings.

The WebSocket connection flow, ticket lifecycle, subscription permissions and event delivery will require implementation-level tests before the service can be considered ready for production.

## 12. Current limitations and pending work

This document describes the initial Feature 36 API contract. Some implementation details still need to be completed and verified.

The main pending areas are:

- The actual WebSocket server implementation.
- The ticket storage mechanism and its final configuration.
- The exact subscription and unsubscription message formats.
- The event payload format and delivery behaviour.
- Integration tests with Feature 12.
- Redis fan-out and replay integration with Feature 37.
- Browser and client-library integration tests.
- Connection limits, reconnection behaviour and production monitoring.

These sections should be updated as implementation and integration work progresses.

## 13. Related resources

- [Feature 36 claim discussion](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/121)
- [Feature 36 implementation PR](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/193)
- [OpenAPI contract](../../api/realtime.yaml)
- [DWMS repository](https://github.com/sas-bergson/Distributed-Waste-Management-System)

---

**Documentation status:** Initial technical reference based on the Feature 36 OpenAPI contract. This document describes the expected behaviour and proposed design. Implementation details will be updated as the service develops.
