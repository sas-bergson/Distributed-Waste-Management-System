# Distributed Waste Management System (DWMS)

Welcome to the technical documentation of the **Distributed Waste Management System (DWMS)**.

DWMS is a distributed platform designed to improve how waste-related information is collected, displayed and managed. It brings together location reporting, map visualisation, real-time communication and supporting services in one system.

This documentation explains the system architecture, its services, API contracts, technical decisions and implementation work contributed by the different development groups.

## About the project

Managing waste collection requires accurate information about waste locations, road conditions and collection requests. When this information is delayed or difficult to access, coordinating collection activities becomes harder.

DWMS addresses this challenge through a set of connected services that allow information to be collected, processed, displayed and shared across the platform.

### Project objectives

| Objective | Description |
|---|---|
| **Objective 1: Waste information collection** | Collect geographic waste deposits, fill levels, waste types and telemetry from citizens, field agents and IoT smart bins. |
| **Objective 2: Colour-coded map** | Display reported waste locations and road conditions using the DWMS versioned colour palette. |
| **Objective 3: Real-time cloud service** | Provide authenticated APIs and live communication channels for map updates and waste-collection requests. |

## System architecture

DWMS follows a distributed service architecture. Each service has its own responsibilities and communicates with other components when information needs to be shared.

The main services include:

| Service | Main responsibility |
|---|---|
| Gateway | Entry point for client requests and service routing. |
| Locations | Handles waste-location information. |
| Map | Supports map-related information and visualisation. |
| Requests | Handles waste-collection requests. |
| Realtime | Manages live communication and updates. |
| Notifications | Supports notification delivery. |
| Analytics | Supports the analysis of collected information. |

The platform also uses supporting technologies such as PostgreSQL with PostGIS, Redis and Mosquitto MQTT.

### Simplified architecture

```mermaid
flowchart TD
    Client[DWMS Clients]
    Gateway[API Gateway]

    subgraph Services[DWMS Services]
        Locations[Locations]
        Map[Map]
        Requests[Requests]
        Realtime[Realtime]
        Notifications[Notifications]
        Analytics[Analytics]
    end

    subgraph Infrastructure[Supporting Infrastructure]
        Database[(PostgreSQL and PostGIS)]
        Redis[(Redis)]
        MQTT[Mosquitto MQTT]
    end

    Client --> Gateway
    Gateway --> Locations
    Gateway --> Map
    Gateway --> Requests
    Gateway --> Realtime

    Locations --> Database
    Map --> Database
    Requests --> Database

    Realtime --> Redis
    Locations --> MQTT
    Notifications --> MQTT
    Analytics --> Database
```

This diagram provides a simplified view of the platform. It is intended to explain the main service relationships, not every internal communication path.

## Explore the documentation

The documentation is organised by service and technical area. Each group maintains the documentation related to its assigned responsibilities.

### Realtime Service

The Realtime Service allows connected applications to receive relevant updates without repeatedly refreshing the application.

[Open the Realtime Service documentation](realtime/index.md)

### API specifications

API contracts describe how services are expected to communicate, including endpoints, authentication requirements, request formats and possible responses.

[View the Realtime OpenAPI specification](api/realtime.yaml)

### Documentation contribution guide

Each development group should keep its documentation within the appropriate service directory.

[Read the documentation contribution policy](CONTRIBUTING-docs.md)

## Documentation approach

The project documentation aims to make technical information understandable and useful to both developers and reviewers.

The documentation uses the following principles:

- **Clear service responsibilities:** Each service documents what it owns and how it interacts with other components.
- **API-first development:** API specifications describe expected behaviour and integration requirements.
- **Practical examples:** Technical pages include request examples, response formats, diagrams and validation instructions where applicable.
- **Implementation transparency:** Proposed designs and documented contracts are distinguished from functionality that has actually been implemented.
- **Continuous updates:** Documentation evolves as development, testing and integration progress.

!!! note "Documentation status"
    The pages published on this site reflect the documentation currently available in the repository. An API contract or proposed architecture does not, by itself, confirm that the corresponding functionality has been implemented or tested.

## Project repository

The source code and documentation are maintained in the DWMS GitHub repository.

[Visit the DWMS GitHub repository](https://github.com/sas-bergson/Distributed-Waste-Management-System)