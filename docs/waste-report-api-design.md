# DWMS – Feature 18: Waste Report API
## Preliminary Design and API Contract Proposal

| Item | Details |
|---|---|
| Project | Distributed Waste Management System (DWMS) |
| Group | Group 4 – Locations |
| Objective | Objective 1 – Waste Location Reporting |
| Feature | 18 – Waste Report API |
| Role | Documentation (DOC) |
| Planned DOC branch | `docs/obj1/report-guide` |
| Expected DOC deliverable | Report Guide tutorial |
| Document status | Preliminary draft – for team review |
| Version | 0.3 |
| Date | 13 December 2026 |

> **Important status note:** This document is a design proposal to support discussion between the IMP, TEST and DOC members. The course material confirms `POST /v1/api/locations` as the DWMS report-creation example and explicitly warns that client-supplied tenant headers must not be trusted. The remaining endpoint paths and schemas below are proposed contract examples. The Photo Attach endpoint itself, tenant-resolution implementation, field requirements, authentication details and MQTT payloads must be checked against the implementation team's OpenAPI contract before being treated as final.

---

## 1. Introduction

The Distributed Waste Management System (DWMS) is a distributed platform intended to collect, manage and visualize information about waste locations. Feature 18, the Waste Report API, belongs to Group 4 – Locations and supports Objective 1: Waste Location Reporting.

The feature provides a standardized way to submit waste reports from human users and, subject to the team's agreement on the IoT integration, smart-bin devices. The submitted information can help the system identify locations that require attention and make the information available to other DWMS services.

This document describes the proposed API behaviour, request and response formats, communication protocols, validation rules, security considerations, team responsibilities and questions that still require confirmation.

## 2. Project Background and Reporting Sources

A waste report may originate from more than one source:

1. **Citizen report:** a citizen notices waste at a location and submits a report through an application or form.
2. **Field-agent report:** an authorized field agent records waste observed during field work.
3. **IoT smart-bin telemetry:** a connected bin uses sensors to measure its state (for example, fill level) and sends telemetry automatically.

Human reports are useful because people can describe situations that a sensor may not detect. However, a human submission can also contain mistakes, inaccurate coordinates, accidental duplicates or deliberately false information. IoT telemetry can provide an additional, machine-generated source of evidence and reduce dependence on manual reporting.

The two sources should complement one another. An IoT reading should not automatically be treated as proof of every type of waste problem: the exact sensors and what they can detect must be specified. For example, a fill-level sensor can estimate how full a smart bin is; it cannot necessarily detect rubbish dumped beside the bin. Camera-based detection, if considered, would be a separate capability requiring explicit approval, privacy safeguards and its own design.

## 3. Objectives

The proposed objectives of Feature 18 are to:

- Receive waste reports through a consistent API.
- Validate the structure and basic plausibility of submitted data.
- Record the report's location, waste type, quantity or volume where applicable, observation time and source.
- Accept an `image_url` reference returned by the separate Photo Attach API without uploading image bytes again in Feature 18.
- Associate each report with a `tenant_id` resolved by the server from the report coordinates and the configured service-area coverage of waste operators.
- Distinguish human-submitted reports from IoT-generated telemetry.
- Return a clear response to the submitting client.
- Make accepted reports available to the Locations service and authorized DWMS components.
- Support testing, traceability and future integration with related features.

## 4. Scope

### 4.1 In scope

- Creating a waste report.
- Retrieving a report by its identifier.
- Listing reports, subject to authorization and supported filters.
- Updating permitted report attributes, if the implementation team approves updates.
- Validating required fields and geographical coordinates.
- Identifying the report source (`CITIZEN`, `FIELD_AGENT` or `IOT_DEVICE`).
- Documenting the proposed HTTP contract.
- Describing how IoT telemetry may be transmitted through MQTT and processed by the Locations service.

### 4.2 Out of scope or dependent on other features

- Photo upload and attachment handling (Feature 19).
- Idempotency implementation for retry-safe creation (Feature 20).
- Final PostGIS schema and database seeding (Feature 21).
- Full MQTT ingestion implementation (Feature 22).
- Staleness and time-to-live processing (Feature 23).
- Automatic computer-vision detection of rubbish, unless separately approved.
- Dispatching collection teams or managing collection requests.

The boundaries above should be reconciled with the latest feature catalogue and the implementation team's agreed scope.

## 5. Actors and Responsibilities

| Actor | Description | Expected interaction |
|---|---|---|
| Citizen | Person who notices waste | Submits a report through a client application |
| Field agent | Authorized worker in the field | Submits an observation with location and waste details |
| Smart bin / IoT device | Connected device equipped with sensors | Publishes telemetry such as fill level and device status |
| Locations Service | Service responsible for waste-location reports | Validates and processes reports |
| API Gateway | Entry point for client-facing API requests | Routes requests and applies gateway-level controls |
| Map Service | DWMS component that presents geographical information | Consumes location information through an approved service interface |
| IMP member | Implements the feature and maintains the API contract | Confirms endpoint and schema decisions |
| TEST member | Verifies expected behaviour | Writes tests for valid and invalid cases |
| DOC member | Documents how the feature works | Maintains the Report Guide and related documentation |

## 6. Proposed High-Level Architecture

### 6.1 Human reporting flow

```text
Citizen / Field Agent
        |
        | HTTPS request (REST / JSON)
        v
    API Gateway
        |
        | Internal service request
        v
  Locations Service
        |
        | Validate and process report
        v
  Approved persistence layer
        |
        v
 Other authorized DWMS services
 (for example, Map Service)
```

### 6.2 IoT reporting flow

```text
Smart Bin Sensors
 (fill-level / status sensors)
        |
        | MQTT publish
        v
     MQTT Broker
        |
        | Topic: dwms/bins/{bin_id}/telemetry
        v
 MQTT Ingestion Component
        |
        | Validate device and telemetry
        v
  Locations Service
        |
        | Normalize into a report/event
        v
 Approved persistence layer
        |
        v
 Other authorized DWMS services
```

The MQTT ingestion component and the Locations Service must follow the project's service boundaries. One service must not directly access another service's private database. Cross-service communication should use an approved HTTP API or messaging mechanism.

The exact component that subscribes to MQTT and the exact persistence workflow must be confirmed with the IMP member and the architecture documentation.

## 7. Functional Requirements

| ID | Requirement |
|---|---|
| FR-01 | The API shall accept a new waste report from an authorized reporting client. |
| FR-02 | The API shall validate required report fields before accepting a report. |
| FR-03 | The API shall validate that latitude and longitude are within their valid geographical ranges. |
| FR-04 | The API shall record the report source, distinguishing human and IoT sources. |
| FR-05 | The API shall provide a way to retrieve a report by its identifier, subject to authorization. |
| FR-06 | The API should support listing reports with approved filters, such as bounding box or report status, if included in the final contract. |
| FR-07 | IoT telemetry shall be validated against an agreed device and message contract before it is treated as a trusted report or event. |
| FR-08 | The system should identify suspicious, malformed or repeated submissions for review rather than blindly treating every human submission as verified. |
| FR-09 | The API shall return appropriate HTTP status codes and a consistent error structure. |
| FR-10 | The API contract shall be documented in OpenAPI before or alongside implementation, following the course's contract-first approach. |

## 8. Data Requirements

The following fields are a proposed starting point. The IMP member must confirm exact field names, types, mandatory status and units.

| Field | Proposed type | Purpose | Required? |
|---|---|---|---|
| `id` | UUID | Unique report identifier generated by the service | Response |
| `latitude` | Number | Latitude in decimal degrees | Yes |
| `longitude` | Number | Longitude in decimal degrees | Yes |
| `waste_type` | String / enum | Category of waste | Yes |
| `quantity` | Number | Estimated quantity, if applicable | To confirm |
| `quantity_unit` | String / enum | Unit for the quantity | To confirm |
| `observed_at` | ISO 8601 datetime | Time the waste was observed or measured | Yes |
| `source_type` | Enum | `CITIZEN`, `FIELD_AGENT` or `IOT_DEVICE` | Yes |
| `reporter_id` | String / UUID | User or agent identifier, where applicable | Conditional |
| `device_id` | String | Identifier of the smart bin or device | Conditional |
| `fill_level_pct` | Number | Bin fill level from 0 to 100 | IoT only, if supported |
| `description` | String | Additional human description | Optional |
| `status` | Enum | Processing or verification status | Server-managed |
| `image_url` | HTTPS URL / URI string | URL returned by Feature 19 Photo Attach API; points to the stored image | Optional; null/omitted if no photo |
| `tenant_id` | UUID / string identifier | Waste-management operator responsible for the geographic service zone (for example, Hysacam or another contracted operator) | Server-managed; included in response, not trusted from client |
| `created_at` | ISO 8601 datetime | Time the service received the report | Server-managed |

**Data modelling note:** a bin's fill level and a report about rubbish dumped at a location are not necessarily the same kind of observation. The team should decide whether IoT telemetry creates a waste report directly or creates a separate bin-status event that the Locations service can use to generate or update a report. Avoid mixing the two meanings in one field.

## 9. Proposed REST API Endpoints

The following endpoints are proposed for discussion. They are resource-oriented: the path names identify resources, while the HTTP method describes the operation.

Base path proposal: `/v1/api/locations`

| Method | Endpoint | Purpose | Proposed success |
|---|---|---|---|
| `POST` | `/v1/api/locations` | Create a waste report | `201 Created` |
| `GET` | `/v1/api/locations` | List reports, with approved filters | `200 OK` |
| `GET` | `/v1/api/locations/{location_id}` | Retrieve one report | `200 OK` |
| `PATCH` | `/v1/api/locations/{location_id}` | Partially update permitted fields | `200 OK` |
| `DELETE` | `/v1/api/locations/{location_id}` | Delete or deactivate a report, if permitted | `204 No Content` |

The Course 3 material explicitly uses `POST /v1/api/locations` as the DWMS example for creating a waste report, and gives examples of `GET /v1/api/locations/:id` and the other resource operations. The final paths and allowed operations must match the IMP member's OpenAPI specification. Feature 19 owns image upload/attachment; Feature 18 receives the resulting URL as a reference. Tenant assignment is performed by the backend from coordinates, not selected by the reporting client.

### 9.1 Create a waste report

**Request**

```http
POST /v1/api/locations HTTP/2
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access_token>
```

Proposed JSON body for a human report:

```json
{
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "quantity": 3,
  "quantity_unit": "BAGS",
  "observed_at": "2026-12-08T08:30:00Z",
  "source_type": "CITIZEN",
  "reporter_id": "user-123",
  "description": "Several bags of household waste are visible beside the road.",
  "image_url": "https://media.example.org/dwms/reports/photo-8452.jpg"
}
```

Proposed JSON body for a field-agent report:

```json
{
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "PLASTIC",
  "quantity": 2,
  "quantity_unit": "BAGS",
  "observed_at": "2026-12-08T09:15:00Z",
  "source_type": "FIELD_AGENT",
  "reporter_id": "agent-045",
  "description": "Plastic waste observed during field inspection.",
  "image_url": "https://media.example.org/dwms/reports/photo-8453.jpg"
}
```

**Proposed success response**

```http
HTTP/2 201 Created
Content-Type: application/json
Location: /v1/api/locations/7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234
```

```json
{
  "id": "7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234",
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "quantity": 3,
  "quantity_unit": "BAGS",
  "observed_at": "2026-12-08T08:30:00Z",
  "source_type": "CITIZEN",
  "image_url": "https://media.example.org/dwms/reports/photo-8452.jpg",
  "tenant_id": "tenant-hysacam-001",
  "status": "PENDING_VERIFICATION",
  "created_at": "2026-12-08T08:31:12Z"
}
```

The `Location` response header identifies the URL of the newly created resource. The status `PENDING_VERIFICATION` is only a proposal; the project team must confirm the report lifecycle and whether human reports require verification.

### 9.1.1 Photo attachment hand-off (`image_url`)

Feature 18 does **not** receive or store the raw image file. The image is uploaded through the separate **Feature 19 – Photo Attach API**. After successful storage, Feature 19 returns an `image_url` (or an agreed photo-resource response containing that URL). The client then includes that URL in the JSON body sent to `POST /v1/api/locations`.

```text
Client
  |
  | 1. Upload image file to Feature 19 (multipart/form-data)
  v
Photo Attach API (Feature 19)
  |
  | 2. Store image and return image_url
  v
Client
  |
  | 3. POST /v1/api/locations with image_url in JSON
  v
Locations Service (Feature 18)
  |
  | 4. Validate and associate the URL with the waste report
  v
Created waste report
```

**Feature 19 endpoint:** the exact HTTP method and path must be taken from the Feature 19 IMP/OpenAPI contract; it is intentionally not invented in this document. The hand-off contract should return at least a stable `image_url` and, preferably, a photo identifier.

Example response from Feature 19 (illustrative only):

```json
{
  "photo_id": "photo-8452",
  "image_url": "https://media.example.org/dwms/reports/photo-8452.jpg"
}
```

Feature 18 then receives only the URL reference, not the image bytes:

```json
{
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "observed_at": "2026-12-08T08:30:00Z",
  "source_type": "CITIZEN",
  "image_url": "https://media.example.org/dwms/reports/photo-8452.jpg"
}
```

The Locations Service should validate that the URL belongs to the trusted storage domain or is a valid reference issued by Feature 19. It should not accept arbitrary URLs that could cause server-side request forgery or link a report to someone else's image. Whether URLs are public, signed or time-limited must be agreed with the Photo Attach implementer. If signed URLs expire, the contract should store a stable photo ID or canonical asset URL rather than an expiring download link.

### 9.1.2 Operator routing and `tenant_id`

A report must be routed to the waste-management operator responsible for the geographic zone where the waste is located. For example, a report in a zone covered by Hysacam should be associated with Hysacam; a report in a zone assigned to a competitor should be associated with that operator. The mapping must come from an authoritative service-area/coverage dataset, not from a guess based on the company name.

The client supplies `latitude` and `longitude`. The Locations backend (or an approved internal tenant/coverage service) performs a point-in-polygon or equivalent geographic lookup and assigns the matching `tenant_id`. **The public client must not choose or override `tenant_id`.** The `tenant_id` is therefore server-managed and is returned in the created report response.

Illustrative response fragment:

```json
{
  "id": "7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234",
  "tenant_id": "tenant-hysacam-001",
  "tenant_name": "Hysacam",
  "latitude": 3.8667,
  "longitude": 11.5167
}
```

`tenant_name` is included for readability only; the stable identifier is `tenant_id`. The actual tenant IDs and coverage boundaries must be supplied by the project configuration/data, not hard-coded from these examples. The team must define what happens when no operator covers a point or when coverage polygons overlap (for example, reject for manual review rather than silently assigning the wrong operator).

The Course 3 trust-boundary rule is important here: if a client sends `X-Tenant-Id` or `tenant_id` in the request, the API Gateway must strip/ignore that untrusted value. If internal services need tenant context, the gateway may inject a trusted internal tenant context after authentication and authorization. A tenant identifier supplied by an external client must never be treated as authoritative.

### 9.2 List waste reports

**Request**

```http
GET /v1/api/locations?limit=20&offset=0 HTTP/2
Accept: application/json
Authorization: Bearer <access_token>
```

Optional filters such as `waste_type`, `source_type`, `status` or a geographic bounding box may be supported only if approved in the OpenAPI contract. Tenant scoping must come from the authenticated caller's authorized tenant context; do not rely on an untrusted `?tenant_id=` query parameter to enforce isolation.

**Proposed response**

```json
{
  "items": [
    {
      "id": "7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234",
      "latitude": 3.8667,
      "longitude": 11.5167,
      "waste_type": "HOUSEHOLD",
      "source_type": "CITIZEN",
      "image_url": "https://media.example.org/dwms/reports/photo-8452.jpg",
      "tenant_id": "tenant-hysacam-001",
      "status": "PENDING_VERIFICATION",
      "observed_at": "2026-12-08T08:30:00Z"
    }
  ],
  "limit": 20,
  "offset": 0,
  "total": 1
}
```

### 9.3 Retrieve one report

**Request**

```http
GET /v1/api/locations/7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234 HTTP/2
Accept: application/json
Authorization: Bearer <access_token>
```

**Proposed response**

```json
{
  "id": "7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234",
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "quantity": 3,
  "quantity_unit": "BAGS",
  "observed_at": "2026-12-08T08:30:00Z",
  "source_type": "CITIZEN",
  "image_url": "https://media.example.org/dwms/reports/photo-8452.jpg",
  "tenant_id": "tenant-hysacam-001",
  "status": "PENDING_VERIFICATION",
  "created_at": "2026-12-08T08:31:12Z"
}
```

### 9.4 Partially update a report

**Request**

```http
PATCH /v1/api/locations/7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234 HTTP/2
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access_token>
```

```json
{
  "description": "Updated after a field-agent inspection.",
  "status": "VERIFIED"
}
```

This example is illustrative. The project must define which roles may change which fields. A citizen should not necessarily be allowed to mark their own report as verified. PATCH should be used for setting permitted values, not for incrementing counters or appending repeated events.

### 9.5 Delete or deactivate a report

**Request**

```http
DELETE /v1/api/locations/7f3a9b21-2c10-4b7d-a88a-2e3c9b7a1234 HTTP/2
Authorization: Bearer <access_token>
```

**Proposed response**

```http
HTTP/2 204 No Content
```

Deletion may be inappropriate for an auditable reporting system. The team should decide whether a report is physically deleted, soft-deleted or marked as rejected/withdrawn. This endpoint should not be implemented until that policy and authorization rules are confirmed.

## 10. IoT Smart-Bin Reporting

### 10.1 Purpose

The IoT option provides an additional reporting source. A smart bin equipped with suitable sensors can periodically measure its fill level and report conditions such as:

- Normal fill level.
- High fill level.
- Full or near-overflow condition.
- Sensor or device fault.
- Last successful measurement time.

This can reduce reliance on human observations for bin-status monitoring. It does not eliminate human reporting: people may report rubbish outside a bin, illegal dumping or other situations that a fill-level sensor cannot observe.

### 10.2 Proposed MQTT topic

Proposed topic:

```text
dwms/bins/{bin_id}/telemetry
```

Example:

```text
dwms/bins/bin-042/telemetry
```

The course 3 material identifies the DWMS topic pattern `dwms/bins/+/telemetry` for telemetry from constrained devices. The `+` is an MQTT single-level wildcard used by a subscriber to receive telemetry from multiple bin IDs.

### 10.3 Proposed IoT telemetry payload

```json
{
  "device_id": "bin-042",
  "observed_at": "2026-12-08T08:45:00Z",
  "fill_level_pct": 92,
  "battery_level_pct": 78,
  "sensor_status": "OK",
  "event_type": "FILL_LEVEL_UPDATE"
}
```

Proposed overflow alert:

```json
{
  "device_id": "bin-042",
  "observed_at": "2026-12-08T08:46:00Z",
  "fill_level_pct": 100,
  "sensor_status": "OK",
  "event_type": "OVERFLOW_THRESHOLD_REACHED"
}
```

The payload is an example, not a confirmed schema. The team must decide the supported sensor types, units, thresholds, timestamps, device identity mechanism and whether telemetry is stored separately from waste reports.

### 10.4 MQTT processing rules to agree on

- Authenticate devices or otherwise establish trusted device identity.
- Check that the `device_id` is registered and authorized to publish.
- Validate payload structure, field ranges and timestamp.
- Reject malformed messages and record an appropriate diagnostic event.
- Define how duplicate or out-of-order messages are handled.
- Decide the MQTT Quality of Service (QoS) level based on delivery requirements.
- Define whether retained messages are appropriate for the telemetry topic.
- Monitor device availability and stale telemetry; coordinate this with Feature 23.
- Do not treat a client-supplied device identifier alone as proof of device authenticity.

MQTT is a messaging protocol, not an HTTP endpoint. The IoT device publishes to the broker topic; an ingestion component subscribes and forwards validated information to the Locations workflow. If the team also wants an HTTP endpoint for administrative device registration or manual telemetry testing, that is a separate API decision.

## 11. HTTP and REST Communication

This section follows the HTTP and REST concepts covered in Course 3.

### 11.1 Anatomy of an HTTP request

An HTTP request contains:

1. **Request line:** method, path and HTTP version.
2. **Headers:** metadata such as content type and authorization.
3. **Blank line:** separates headers from the body.
4. **Body:** optional payload, commonly JSON for this API.

Example:

```http
POST /v1/api/locations HTTP/2
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access_token>

{
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "source_type": "CITIZEN"
}
```

The response has a status line, headers, a blank line and an optional body.

### 11.2 HTTP methods

| Method | Meaning | Proposed DWMS use | General property |
|---|---|---|---|
| `GET` | Retrieve a resource | List or read waste reports | Safe and idempotent |
| `POST` | Create a resource or submit an action | Create a waste report | Not idempotent by default |
| `PUT` | Replace a resource at a known URL | Only if full replacement is required | Idempotent when correctly implemented |
| `PATCH` | Partially update a resource | Set permitted report fields | Idempotency depends on the patch operation |
| `DELETE` | Delete a resource | Delete/deactivate a report, if permitted | Idempotent when correctly implemented |

A GET request must not perform an operation that changes system state. For example, retrieving a report must not create a report or change its verification status.

### 11.3 Important HTTP headers

| Header | Purpose |
|---|---|
| `Content-Type: application/json` | Indicates that the request body is JSON |
| `Accept: application/json` | Indicates that the client expects a JSON response |
| `Authorization: Bearer <token>` | Carries an access token when authentication is required |
| `Idempotency-Key: <unique-key>` | Allows a client to retry a non-idempotent creation request safely, once Feature 20's behaviour is agreed |
| `X-Request-Id: <id>` | Helps trace a request across services and logs |
| `Location: <resource-url>` | In a successful `201 Created` response, identifies the newly created resource |

The API Gateway must control which headers it trusts. In particular, it must strip or ignore client-supplied `X-Tenant-Id` headers. If downstream services require tenant context, the gateway may add a trusted internal tenant header after validating the authenticated caller and the location/coverage context. A client-supplied `tenant_id` in the JSON body is also ignored or rejected; the backend derives the tenant from coordinates.

### 11.4 HTTP status codes

| Code | Meaning | Example in this feature |
|---|---|---|
| `200 OK` | Request succeeded | Report retrieved or updated |
| `201 Created` | A new resource was created | Waste report accepted and created |
| `204 No Content` | Request succeeded with no response body | Approved deletion/deactivation operation |
| `304 Not Modified` | Cached representation has not changed | Only if conditional requests and caching are implemented |
| `400 Bad Request` | Request is malformed | Invalid JSON or missing required structure |
| `401 Unauthorized` | Authentication is missing or invalid | Missing/expired access token |
| `403 Forbidden` | Caller is authenticated but not allowed | Citizen attempts a restricted operation or a user tries to access another tenant's report |
| `404 Not Found` | Resource does not exist or is not visible | Unknown report ID |
| `409 Conflict` | Request conflicts with current state | Duplicate report conflict or state conflict, as defined by contract |
| `413 Content Too Large` | Request payload is too large | Oversized payload |
| `422 Unprocessable Content` | Structure is valid but values are invalid or cannot be processed | Latitude outside valid range, invalid/untrusted photo reference, or no operator coverage for the coordinates |
| `429 Too Many Requests` | Rate limit exceeded | Client sends too many submissions |
| `500 Internal Server Error` | Unexpected server failure | Unhandled service error |
| `502 Bad Gateway` | Gateway receives an invalid upstream response | Upstream service failure translated by gateway |
| `503 Service Unavailable` | Service is temporarily unavailable | Locations service is not ready |
| `504 Gateway Timeout` | Gateway did not receive a timely upstream response | Locations service timeout |

The exact status code for each failure must be consistent with the shared DWMS error contract. A `429` response may include `Retry-After` to tell the client when to retry.

### 11.5 Idempotency and retries

A POST request normally creates a new resource. If a client sends the same POST twice, the server may create two reports. This is a risk when a mobile device loses its network connection after sending a report and retries because it did not receive the first response.

Feature 20 is associated with idempotency. A proposed future request header is:

```http
Idempotency-Key: 01JEV8M9Q3EXAMPLE
```

The server should use the agreed key scope and retention policy to recognize a retry and return the original result instead of creating a duplicate. The exact implementation belongs to Feature 20 and must not be claimed as implemented by Feature 18 unless confirmed.

### 11.6 REST resource design

The path should normally identify a resource, while the HTTP method describes the operation. For example:

- `GET /v1/api/locations` – retrieve the collection.
- `POST /v1/api/locations` – create a report in the collection.
- `GET /v1/api/locations/{location_id}` – retrieve one report.

Avoid designing a read endpoint as an action such as `GET /locations/{id}/verify` if it changes state. State-changing actions require an appropriate method and a clearly defined resource or action contract.

## 12. OpenAPI and Contract-First Development

The Course 3 material introduces OpenAPI and a contract-first workflow: define the API paths, schemas, parameters, request examples, response examples and status codes before or alongside implementation.

For Feature 18, the IMP member should maintain the authoritative OpenAPI specification. The DOC member should use that contract to write accurate usage instructions. The TEST member should derive tests from the agreed contract.

The OpenAPI contract should describe at least:

- API title and version.
- Paths and HTTP methods.
- Path and query parameters.
- Request body schemas.
- Response schemas.
- Authentication requirements.
- Success and error status codes.
- Examples for human and, if applicable, IoT-originated reports.
- Reusable error response definitions.

Do not maintain a separate, conflicting schema in the tutorial. When the OpenAPI contract changes, the tutorial and tests should be reviewed.

## 13. Validation, Reliability and False-Report Mitigation

Human reports can be inaccurate or deliberately misleading. IoT data can also be wrong because of faulty sensors, poor installation, tampering or connectivity problems. Neither source should be treated as automatically infallible.

Proposed safeguards for team discussion:

- Validate coordinates and required fields.
- Record the source type and the authenticated identity or registered device identity.
- Apply rate limits to human-facing submission endpoints.
- Detect repeated submissions with matching location, time and content.
- Use Feature 20's idempotency mechanism for safe retries.
- Keep an auditable record of verification or rejection decisions.
- Use a verification status such as `PENDING_VERIFICATION`, `VERIFIED` or `REJECTED` only if the team approves this lifecycle.
- Compare IoT readings with plausible ranges and previous device readings.
- Flag suspicious readings or unusual submission patterns for review.
- Do not automatically reject all reports that lack IoT confirmation: many waste situations may not be observable by a smart bin.

The exact verification workflow, thresholds and moderation responsibility are open decisions. Avoid presenting these safeguards as already implemented.

## 14. Error Response Proposal

A consistent error response makes failures easier for clients and developers to understand.

Proposed example:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The submitted coordinates are invalid.",
    "details": [
      {
        "field": "latitude",
        "issue": "Must be between -90 and 90."
      }
    ],
    "request_id": "req-01JEV8M9Q3EXAMPLE"
  }
}
```

The final error envelope should follow the shared DWMS contract if one already exists. Avoid exposing stack traces, internal database details, secrets or sensitive implementation information to clients.

## 15. Security Considerations

- Use HTTPS for client-to-gateway communication.
- Authenticate users and devices using the project's approved identity mechanism.
- Apply role-based authorization to create, read, update and delete operations.
- Validate all input on the server, even if the client performs validation.
- Protect MQTT broker access with appropriate device authentication and topic-level permissions.
- Do not trust a device ID or reporter ID supplied in an unverified request body.
- Never trust a client-supplied `tenant_id` or `X-Tenant-Id`; derive tenant assignment from authoritative geographic coverage data and trusted identity context.
- Validate `image_url` against the trusted Photo Attach storage/asset domain; do not fetch arbitrary client-provided URLs.
- Avoid logging access tokens, passwords or unnecessary personal data.
- Apply rate limiting and abuse monitoring to public-facing reporting endpoints.
- Keep service database ownership boundaries intact; do not access another service's database directly.
- Define retention and privacy rules for reporter identifiers and any future image data.

Authentication method, token format, MQTT security configuration and data-retention policy remain to be confirmed.

## 16. Integration and Dependencies

- **Feature 12:** listed as a dependency for Feature 18 in the feature catalogue. The exact dependency behaviour should be checked with the team before implementation.
- **Feature 19 – Photo Attach:** owns image upload/storage. It returns an `image_url` (and preferably a stable photo ID); Feature 18 accepts that URL in the report JSON and associates it with the report. The exact Feature 19 endpoint and URL lifecycle must be confirmed from its OpenAPI contract.
- **Feature 20 – Idempotency:** relevant to safely retrying report-creation POST requests.
- **Feature 21 – PostGIS Schema & Seeding:** related to geographical persistence and depends on Feature 18 according to the feature catalogue. Confirm sequencing and shared schema decisions with the team.
- **Feature 22 – MQTT Ingestion:** the likely home for the smart-bin MQTT ingestion work. Coordinate the telemetry contract with its implementer.
- **Feature 23 – Staleness TTL:** relevant to determining when old device readings or reports should be considered stale.

Cross-service data access should use approved service APIs or messaging. A service should not directly read or write another service's private database.

## 17. Testing Considerations

The TEST member should prepare tests from the final API contract. Proposed test scenarios include:

### 17.1 Human report tests

- Submit a valid citizen report.
- Submit a valid field-agent report.
- Submit a report with a valid `image_url` returned by Feature 19 and verify that Feature 18 stores the reference, not the image bytes.
- Reject or ignore an untrusted external `image_url` according to the agreed allow-list policy.
- Verify that `tenant_id` is assigned from the report coordinates and the configured operator coverage.
- Verify that a client-supplied `tenant_id` or `X-Tenant-Id` cannot force routing to another operator.
- Verify the behaviour for coordinates outside all operator coverage zones and for overlapping coverage zones.
- Reject a request with missing required fields.
- Reject invalid latitude or longitude.
- Reject an unsupported waste type.
- Reject malformed JSON.
- Verify that an unauthenticated request is rejected when authentication is required.
- Verify that a user cannot perform an operation outside their role.
- Retrieve an existing report.
- Return the correct result for an unknown report ID.
- Verify pagination and filters if they are part of the final contract.

### 17.2 IoT tests

- Accept a valid telemetry message from a registered device.
- Reject a message from an unknown or unauthorized device.
- Reject invalid fill-level values (for example, below 0 or above 100).
- Handle malformed JSON.
- Handle duplicate or out-of-order messages according to the agreed policy.
- Handle a device that stops sending telemetry.
- Verify that the system distinguishes device telemetry from a human-submitted report.

### 17.3 Reliability and security tests

- Verify that retry behaviour follows the idempotency contract once Feature 20 is implemented.
- Verify rate limiting.
- Verify that error responses do not expose internal details.
- Verify that request IDs are available for troubleshooting.
- Verify that service boundaries are respected.

## 18. Preliminary Acceptance Criteria

Feature 18 may be considered ready for review when:

1. The final OpenAPI contract defines the approved endpoints and schemas.
2. A valid human report can be submitted and receives the agreed success response.
3. Invalid report data is rejected with the agreed error structure.
4. A report can be retrieved by its identifier, subject to authorization.
5. Source information is recorded consistently.
6. A report may reference an image through `image_url` returned by Feature 19 without sending the image file again to Feature 18.
7. `tenant_id` is derived server-side from the geographic coverage mapping and cannot be overridden by the client.
8. The team has agreed whether IoT telemetry is handled directly by Feature 18 or by the separate MQTT ingestion feature.
9. The agreed IoT message contract and trust checks are documented, if IoT is included in this feature's scope.
10. Automated tests cover the agreed success and failure scenarios.
11. The documentation matches the implementation and OpenAPI specification.
12. Security, authorization and service-boundary decisions have been reviewed.

These are preliminary criteria and must be aligned with the feature's official definition of done.

## 19. Open Questions and Decisions to Confirm

The following points must be discussed with the IMP and TEST members and, where necessary, the instructor:

1. Is the authoritative create endpoint exactly `POST /v1/api/locations`?
2. What is the exact Feature 19 Photo Attach endpoint, and does its response return a stable `image_url`, a `photo_id`, or both?
3. Which storage domains/URL formats are trusted, and are image URLs public, signed or time-limited?
4. Which service owns the operator coverage polygons and resolves the `tenant_id`?
5. What are the authoritative tenant IDs and geographic boundaries for Hysacam and each other operator?
6. What should happen if a report falls outside all coverage zones or inside overlapping zones?
7. Are list, retrieve, update and delete operations all required for Feature 18?
8. What are the official waste categories and allowed values?
9. Which fields are mandatory for a human report?
10. What quantity units are supported?
11. Which coordinate reference system and precision are required?
12. Which authentication and authorization mechanism is used?
13. What is the official success and error response schema?
14. Is the `Location` response header required for `201 Created`?
15. Is idempotency implemented by Feature 20, and what is its exact header and key-retention policy?
16. Will smart-bin telemetry create a waste report, or will it create a separate bin-status event?
17. Which sensors are available, and what can each sensor reliably detect?
18. Is the MQTT topic exactly `dwms/bins/{bin_id}/telemetry`?
19. What MQTT QoS, retained-message and device-authentication rules are required?
20. Who verifies human reports and suspicious device readings?
21. What is the report lifecycle and who can change its status?
22. What is the data-retention policy?
23. Which service owns the data and what is the approved persistence contract?
24. Which parts of IoT ingestion belong to Feature 22 rather than Feature 18?
## 20. How Group 4 Should Work Together

The Course 2 assignment rules explain that each feature is divided into three separate roles. These roles are complementary: they work on the same feature, but each member owns a distinct contribution.

### 20.1 Role division

| Role | Main responsibility | Expected first artefact within 48 hours |
|---|---|---|
| IMP – Implementer | Implements the feature and writes/maintains its OpenAPI specification | OpenAPI specification change |
| TEST – Tester | Writes tests that express the expected behaviour, initially failing until the implementation is ready | A failing test |
| DOC – Documenter | Writes the tutorial, relevant ADR documentation and docstrings | Tutorial outline containing headings only |

Each role has its own branch, pull request, reviewer and merge. The three members should coordinate, but they should not overwrite one another's work or assume that one role replaces another.

### 20.2 Recommended collaboration workflow for Feature 18

1. **Read the feature definition together.** Confirm Feature 18's scope, its dependency and the current ready-set status before claiming or starting repository work.
2. **Agree on the API contract.** The IMP proposes the paths, methods, schemas and status codes in OpenAPI. The TEST member checks that the contract is testable. The DOC member checks that the contract can be explained clearly.
3. **Discuss IoT boundaries.** Agree whether Feature 18 receives only human reports while Feature 22 owns MQTT ingestion, or whether any IoT-related processing belongs directly in Feature 18. Coordinate the topic and payload with the Feature 22 member.
4. **Work in parallel on separate responsibilities.** IMP implements the approved contract; TEST writes and runs tests; DOC prepares the tutorial and keeps it aligned with the contract.
5. **Review one another's work.** Raise specific questions and suggestions. Do not silently invent missing requirements. Mark unresolved details as TBD and ask the responsible teammate or reviewer.
6. **Keep artefacts connected.** The tutorial should link to the relevant OpenAPI specification and implementation where available. Tests should verify the same contract described by the documentation.
7. **Use separate branches and PRs.** Follow the exact branch naming and claim rules in the repository. Each member submits their own contribution for review.
8. **Update documentation after decisions change.** If the IMP changes a field or endpoint, the DOC and TEST members should review their artefacts too.

### 20.3 Feature 18 role coordination

- **IMP member:** confirm the endpoint list, request/response schemas, validation, authentication and service integration; maintain the OpenAPI contract.
- **TEST member:** prepare positive, negative, authorization, validation and (if in scope) IoT-related tests.
- **DOC member:** explain how to use the API, document examples and errors, maintain the Report Guide, and identify unresolved decisions.
- **All three members:** agree on scope, communicate blockers, review the contract and avoid contradictory assumptions.

### 20.4 Important project rules from Course 2

- The feature catalogue contains 51 features and three roles per feature (IMP, TEST and DOC), giving 153 role modules.
- The course notes describe 120 assigned modules and 33 stretch modules.
- Only modules in the project's ready set should be claimed; dependencies must be satisfied first.
- Each role has its own branch, PR, reviewer and merge.
- The first artefact is expected within 48 hours: OpenAPI change for IMP, failing test for TEST, and tutorial outline (headings only) for DOC.
- The team lab is collaborative: the IMP, TEST and DOC members contribute different but connected artefacts.

**Practical implication for the DOC member:** this detailed design draft is useful for team discussion, but it is not the same as the official first 48-hour DOC artefact if the course rule requires headings only. Prepare the tutorial outline separately when that rule applies.

## 21. Documentation Plan

The DOC work can proceed in stages:

1. Prepare the tutorial outline with headings only, as required by the 48-hour first-artefact rule.
2. Review the IMP member's OpenAPI contract and confirm that examples match it.
3. Expand the outline into the Report Guide, explaining setup, endpoint usage, request bodies, responses and errors.
4. Include human and IoT flows only to the extent that the team confirms they belong in the feature's scope.
5. Add links to relevant architecture decisions and related features.
6. Update the guide after implementation and tests are reviewed.

## 22. References

- DWMS GitHub repository: https://github.com/sas-bergson/Distributed-Waste-Management-System
- Project `README.md`.
- Project `SUB_MODULES.md` / feature catalogue.
- Project `CONTRIBUTING.md`.
- Course 2: *Distributed Systems and Cloud Computing – Architecture & Decomposition: From Monolith to Microservices* (Engr. Daniel Moune).
- Course 3: *Distributed Systems and Cloud Computing – Communication: HTTP, REST, OpenAPI & MQTT* (Engr. Daniel Moune, 30 November 2026).

## 23. Document Status

**Preliminary Design and API Contract Proposal – Version 0.3 – For Group Review**

This document is intended to support discussion and coordination among the Group 4 IMP, TEST and DOC members. It does not replace the official OpenAPI contract, the implementation, automated tests or the final Report Guide. Any unconfirmed endpoint, field, protocol setting, IoT capability or workflow must be validated before implementation and publication as final project documentation.
