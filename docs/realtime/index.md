# Realtime Service

The DWMS Realtime Service provides live communication between the platform and connected clients.

Instead of requiring users to refresh the application whenever information changes, the service provides a communication channel through which authorised clients can receive relevant updates.

These updates may concern waste reports, map information and Service Provider (SPF) requests.

## Service responsibilities

The Realtime Service is organised around two main features.

| Feature | Responsibility |
|---|---|
| **Feature 36: WebSocket Hub** | Manages client connections, authentication, subscriptions and delivery of authorised messages. |
| **Feature 37: Redis Fan-out and Replay** | Distributes event messages between realtime service instances and supports event replay. |

The service also depends on **Feature 12** for access-token validation.

## How the service works

The connection process starts when a client requests permission to connect.

1. The client sends its access token to the connection-ticket endpoint.
2. The service validates the token and checks the user's tenant membership.
3. The service returns a temporary, single-use connection ticket.
4. The client uses that ticket to establish a WebSocket connection.
5. Feature 36 manages the connection and checks subscription permissions.
6. Relevant events can be distributed through Feature 37 and delivered to connected clients.

### Service interaction

```mermaid
flowchart TD
    Client[DWMS Client]
    Identity[Feature 12: Identity Provider]
    Hub[Feature 36: WebSocket Hub]
    Redis[Feature 37: Redis Fan-out and Replay]
    Business[Business Services]
    Database[(Business Databases)]

    Client -->|Access token| Hub
    Hub -->|Validate token| Identity
    Hub -->|Authenticated connection| Client

    Business -->|Business event| Redis
    Redis -->|Distributed event| Hub
    Hub -->|Authorised update| Client

    Business --> Database
```

The diagram describes the expected interaction between the features. It does not imply that every integration is already implemented.

## Feature documentation

### Feature 36: WebSocket Hub

Feature 36 is responsible for managing authenticated WebSocket connections.

Its responsibilities include connection establishment, ticket validation, tenant access checks, subscriptions and message delivery.

The technical reference explains the connection process, API endpoints, authentication rules, proposed class design, deployment information and current implementation gaps.

[Read the Feature 36 technical reference](reference/websocket-hub.md)

### Feature 37: Redis Fan-out and Replay

Feature 37 handles event distribution between realtime service instances using Redis.

It supports communication between multiple instances so that events can reach the appropriate connected clients.

Redis is used for event distribution and replay. It does not replace the databases owned by the individual DWMS business services.

Detailed Feature 37 documentation should be maintained by its assigned contributor.

## API specification

The Feature 36 API contract is documented using OpenAPI 3.1.0.

It describes:
- Connection-ticket creation.
- Authenticated WebSocket connection establishment.
- Service health checks.
- Service readiness checks.
- Expected HTTP responses and error conditions.

[View the Realtime OpenAPI specification](../api/realtime.yaml)

## Authentication and access control

Authentication is based on the access token provided by Feature 12.

The client does not select its tenant by sending an arbitrary `tenant_id`. Tenant identity and membership must be resolved and checked by the server.

Subscription requests must also be checked before the client is allowed to receive information about a particular topic.

These checks help prevent one organisation from accessing another organisation's information.

## Current documentation status

Feature 36 currently follows a contract-first documentation approach.

The OpenAPI specification describes the expected API behaviour. It should not be interpreted as proof that the complete WebSocket server, ticket storage or message-delivery implementation is already available.

Integration and implementation tests are required to verify the complete connection and event-delivery process.

## Related resources

- [Feature 36 claim discussion](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/121)
- [Feature 36 implementation pull request](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/193)
- [DWMS repository](https://github.com/sas-bergson/Distributed-Waste-Management-System)
- [Documentation contribution policy](../CONTRIBUTING-docs.md)