DWMS -- Feature 20: Idempotency

Preliminary Design and Documentation Guide

  -------------------------- ---------------------------------------------------
  Item                       Details
  Project                    Distributed Waste Management System (DWMS)
  Group                      Group 4 -- Locations
  Objective                  Objective 1 -- Waste Location Reporting
  Feature                    20 -- Idempotency
  Author                     Benenwei Candy-Bright
  Matricule                  ICTU20234458
  GitHub                     \@candyB77
  Role                       Documentation (DOC -- 2nd Documenter)
  Planned DOC branch         docs/obj1/idempotency-adr
  Implementation branch      feat/obj1/idempotency
  Testing branch             test/obj1/idemptency
  Expected DOC deliverable   Idempotency Architecture and Implementation Guide
  Document status            Preliminary draft -- for team review
  Version                    0.1
  Date                       14 December 2026
  -------------------------- ---------------------------------------------------

Important status note: This document is a preliminary design and
documentation proposal for coordination between the IMP, TEST and DOC
members. The exact endpoint paths, header name, key scope, storage
mechanism, retention period, response replay rules and error behaviour
must be confirmed against the repository, the implementation team\'s API
contract and the instructor\'s requirements before being treated as
final.

## 1. Introduction

The Distributed Waste Management System (DWMS) is a distributed platform
intended to collect, manage and visualize information about waste
locations. Feature 20 -- Idempotency belongs to Group 4 -- Locations and
contributes to Objective 1: Waste Location Reporting.

Idempotency is a reliability property that allows a client to safely
repeat a request without causing the same intended operation to be
applied more than once. It is especially important in distributed
systems because network interruptions, timeouts and lost responses can
make a client uncertain whether a request was successfully processed.

This document describes the proposed idempotency behaviour, request
lifecycle, API expectations, storage considerations, security controls,
testing scenarios, dependencies, team responsibilities and decisions
that remain to be confirmed.

## 2. Project Background and Problem Statement

A user or field agent may submit a waste report through a mobile
application. The client sends the request to the API, but the network
may fail before the response reaches the device. The server may already
have created the report even though the client did not receive
confirmation. If the client retries the request without protection, the
system may create a second report for the same action.

Similar retry situations can occur when a gateway retries an upstream
request, when a device reconnects after being offline, or when a client
application automatically resends a timed-out request.

Idempotency provides a controlled way to recognize a retry of the same
logical operation and return a consistent result instead of repeating
the operation. It does not mean that every two requests with identical
bodies are necessarily duplicates; the system needs an agreed key and
scope to identify the same operation.

## 3. Objectives

Prevent duplicate resource creation when a client retries the same
logical request.

Provide a consistent response for repeated requests using the same valid
idempotency key.

Improve reliability when clients experience timeouts, connection loss or
uncertain outcomes.

Protect data consistency across API and persistence operations.

Define how keys are generated, scoped, stored, validated and expired.

Provide clear behaviour for concurrent requests that use the same key.

Make idempotency behaviour observable and testable.

Document the contract so that implementation, testing and client
integration use the same rules.

## 4. Scope

### 4.1 In scope

Idempotency support for selected state-changing API operations,
especially waste-report creation where approved.

Receiving and validating an idempotency key from the client.

Associating a key with the authenticated caller or tenant and the
intended operation.

Detecting a repeated request with the same key.

Returning the original result for a completed duplicate request,
according to the agreed contract.

Detecting reuse of the same key with a different request payload.

Handling simultaneous requests that use the same key.

Storing the operation result and its processing state.

Defining key expiry and retention behaviour.

Documenting security, error handling, logging and testing requirements.

### 4.2 Out of scope or dependent on other features

Defining the full Waste Report API resource model (Feature 18).

Photo upload and attachment storage (Feature 19).

JWT login and refresh implementation (Feature 12).

Final database schema and geographical persistence (Feature 21), except
where an idempotency record needs persistence.

MQTT ingestion and telemetry-specific deduplication, unless explicitly
included in the approved Feature 20 scope.

A general-purpose distributed transaction platform.

Guaranteeing exactly-once delivery across every external service or
message broker.

Changing the business meaning of a waste report or deciding whether two
similar reports describe the same real-world incident.

The boundaries above must be reconciled with the latest feature
catalogue and the implementation team\'s agreed scope.

## 5. Actors and Responsibilities

  ---------------------------- ----------------------------------------- -----------------------------------------------------------------------------------
  Actor                        Description                               Expected interaction
  Citizen / Field agent        Person submitting a waste report          Sends a request with an idempotency key and retries safely when required
  Client application           Web or mobile application                 Generates and preserves a key for one logical operation
  API Gateway                  Entry point for API requests              Routes requests and applies gateway-level controls without changing key semantics
  Locations / Report Service   Service responsible for waste reports     Validates the request and applies the idempotency workflow
  Idempotency store            Persistence for key and operation state   Stores key scope, request fingerprint, status and replayable result
  Authentication service       Provides caller identity                  Supplies trusted identity information used to scope a key
  IMP member                   Implements the feature                    Confirms the API contract and implementation behaviour
  TEST member                  Verifies expected behaviour               Tests first request, retry, conflict, concurrency and expiry cases
  DOC member                   Documents the feature                     Maintains the Idempotency Guide and records unresolved decisions
  ---------------------------- ----------------------------------------- -----------------------------------------------------------------------------------

## 6. Proposed High-Level Architecture

### 6.1 Request processing flow

Client Application

\|

\| HTTPS request + Idempotency-Key

v

API Gateway

\|

\| Authenticated request

v

Locations / Report Service

\|

\| Validate key and calculate request fingerprint

v

Idempotency Handler

\|

\| Check or reserve key atomically

v

Idempotency Store

\|

\| New key / existing completed key / in-progress key

v

Business Operation

\|

\| Create waste report once

v

Report Persistence

\|

\| Store final outcome for replay

v

Return response to client

The diagram is a proposed logical flow. The implementation team must
confirm whether the idempotency handler is part of the Locations
service, a shared middleware component or a separate service. The final
design should avoid unnecessary cross-service coupling.

### 6.2 First request flow

The client creates a unique key for one logical operation.

The client sends the request with the key and the required
authentication.

The server authenticates the caller and validates the request.

The server calculates a stable fingerprint of the relevant request
content.

The server atomically checks whether the key already exists in the
agreed scope.

If the key is new, the server reserves it and processes the business
operation.

The server records the final outcome associated with the key.

The server returns the result to the client.

### 6.3 Retry flow

The client does not receive a response or otherwise has an uncertain
outcome.

The client retries the same logical operation using the same idempotency
key.

The server finds the existing key in the same scope.

The server compares the incoming request fingerprint with the stored
fingerprint.

If the request matches and processing is complete, the server returns
the stored result according to the API contract.

The business operation is not executed again.

## 7. Functional Requirements

  ------- --------------------------------------------------------------------------------------------------------------------------------------------------
  ID      Requirement
  FR-01   The API shall accept an idempotency key for operations identified as requiring retry protection.
  FR-02   The server shall validate the presence and format of the key according to the approved contract.
  FR-03   The server shall scope keys using trusted caller or tenant identity and the relevant operation.
  FR-04   The server shall associate a new key with a request fingerprint.
  FR-05   The server shall prevent the same key and same logical request from executing the business operation more than once within the retention window.
  FR-06   The server shall return a consistent result for a completed duplicate request, as defined by the contract.
  FR-07   The server shall detect reuse of a key with a different request fingerprint.
  FR-08   The server shall define and handle requests that arrive concurrently with the same key.
  FR-09   The system shall define how incomplete or failed operations are represented and retried.
  FR-10   The system shall define key expiration and cleanup behaviour.
  FR-11   The system shall avoid exposing sensitive request or response data through idempotency records and logs.
  FR-12   Automated tests shall verify success, retry, conflict, concurrency, expiry and failure scenarios.
  ------- --------------------------------------------------------------------------------------------------------------------------------------------------

## 8. Data Requirements

The following fields are a proposed starting point for an idempotency
record. The IMP member must confirm the exact field names, types,
indexes, mandatory status and storage technology.

  --------------------- ------------------------ --------------------------------------------------- ----------------
  Field                 Proposed type            Purpose                                             Required?
  id                    UUID                     Unique identifier for the idempotency record        Yes
  key                   String                   Client-provided idempotency key                     Yes
  scope                 String / composite key   Identifies caller or tenant and operation           Yes
  request_fingerprint   String / hash            Represents the relevant request content             Yes
  status                Enum                     Processing state such as IN_PROGRESS or COMPLETED   Yes
  response_status       Integer                  HTTP status of the completed operation              When completed
  response_body         JSON / reference         Replayable response or a safe reference to it       To confirm
  resource_id           UUID / string            Identifier of the created or affected resource      If applicable
  created_at            Timestamp                Time the key was first accepted                     Yes
  updated_at            Timestamp                Time the record was last updated                    Yes
  expires_at            Timestamp                Time after which the key may be removed or reused   To confirm
  --------------------- ------------------------ --------------------------------------------------- ----------------

Data modelling note: the key should not be treated as globally unique
unless the team explicitly chooses that policy. A scoped uniqueness
constraint is usually needed so that separate users or tenants do not
interfere with one another. The exact scope must be agreed and enforced
consistently.

## 9. Proposed API Contract

The following examples are proposals for discussion. They must be
checked against the authoritative OpenAPI specification and the actual
implementation. Feature 18 identifies waste-report creation as a POST
operation; Feature 20 may add idempotency behaviour to that operation.

Illustrative request header:

POST /v1/api/locations HTTP/2

Content-Type: application/json

Accept: application/json

Authorization: Bearer \<access_token\>

Idempotency-Key: 01JEV8M9Q3EXAMPLE

Illustrative request body:

{

\"latitude\": 3.8667,

\"longitude\": 11.5167,

\"waste_type\": \"HOUSEHOLD\",

\"quantity\": 3,

\"quantity_unit\": \"BAGS\",

\"observed_at\": \"2026-12-14T08:30:00Z\",

\"source_type\": \"CITIZEN\",

\"description\": \"Several bags of household waste are visible beside
the road.\"

}

### 9.1 First successful request

If the key is new and the request is valid, the service processes the
operation and returns the normal success response defined by the Waste
Report API.

HTTP/2 201 Created

Content-Type: application/json

Location: /v1/api/locations/{report_id}

{

\"id\": \"{report_id}\",

\"latitude\": 3.8667,

\"longitude\": 11.5167,

\"waste_type\": \"HOUSEHOLD\",

\"status\": \"PENDING_VERIFICATION\"

}

The response body is illustrative. The authoritative report schema and
status values belong to Feature 18.

### 9.2 Repeated request with the same key and same payload

If the same authenticated caller repeats the same logical request using
the same key while the stored result is still valid, the service should
not create another report. It should return the original outcome in
accordance with the agreed replay policy.

The exact status code, replay headers and whether the response body is
byte-for-byte identical must be confirmed by the IMP member and recorded
in the OpenAPI contract.

### 9.3 Same key with a different payload

If a caller reuses a key but changes the request content, the service
should reject the request rather than treating it as a retry of the
original operation.

HTTP/2 409 Conflict

Content-Type: application/json

{

\"error\": {

\"code\": \"IDEMPOTENCY_KEY_REUSED\",

\"message\": \"The idempotency key has already been used with a
different request.\"

}

}

The response is a proposed example. The final error code and envelope
must follow the shared DWMS error contract.

### 9.4 Request still being processed

If a second request arrives while the first request with the same key is
still in progress, the service needs a defined policy. Possible
approaches include returning a conflict or retry-later response, waiting
briefly for the first request, or returning an operation-status
response. The team must select one approach and document its status code
and retry guidance.

### 9.5 Missing or invalid key

For an operation where an idempotency key is mandatory, the server
should reject a missing or malformed key with a clear client error.
Whether the key is mandatory for every POST operation or only selected
operations remains a contract decision.

## 10. Idempotency Key Lifecycle

### 10.1 Key generation

The client should generate a sufficiently unique, unpredictable
identifier for each logical operation.

The client must reuse the same key when retrying that operation.

The client must generate a new key for a genuinely new operation, even
if its request body resembles an earlier request.

The client should persist the key for as long as it may need to retry
after a timeout or application restart.

The key should not contain passwords, access tokens, personal
information or other secrets.

### 10.2 Key scope

The team should define whether a key is unique per user, tenant, API
operation, endpoint or another combination. A proposed scope is the
authenticated tenant or caller identity together with the operation name
or route. The scope must be derived from trusted authentication context
rather than an untrusted client-supplied identity field.

### 10.3 Request fingerprint

The request fingerprint is used to determine whether a repeated key
represents the same request. The implementation should define which
parts of the request are included, how JSON is normalized, and whether
headers or query parameters affect the fingerprint. Volatile values such
as trace IDs should generally not make otherwise identical requests
appear different.

### 10.4 Expiration and retention

Idempotency records cannot necessarily be stored forever. The team must
select a retention window that is long enough for expected client
retries and operational recovery. After expiry, the system\'s behaviour
for a reused key must be explicit. A key that has expired may be treated
as new only if the contract and business rules permit it.

### 10.5 Cleanup

Expired records may be removed by a scheduled cleanup process or storage
TTL feature. Cleanup must not remove a record while its operation is
still being processed. The chosen approach should be observable and
should not compromise the uniqueness guarantee during the retention
period.

## 11. HTTP and REST Communication

### 11.1 HTTP request structure

An HTTP request contains a request line, headers, a blank line and an
optional body. The idempotency key is proposed as a request header
because it describes the identity of the logical operation rather than
the waste report resource itself.

### 11.2 HTTP methods and idempotency

  -------- --------------------------------------- ------------------------------------------------
  Method   Meaning                                 General idempotency property
  GET      Retrieve a resource                     Safe and idempotent when correctly implemented
  POST     Create a resource or submit an action   Not idempotent by default
  PUT      Replace a resource at a known URL       Idempotent when correctly implemented
  PATCH    Partially update a resource             Depends on the patch operation
  DELETE   Delete a resource                       Idempotent when correctly implemented
  -------- --------------------------------------- ------------------------------------------------

HTTP method idempotency and application-level idempotency keys are
related but not identical. GET, PUT and DELETE are defined to have
idempotent semantics when implemented correctly. A POST request is not
idempotent by default; an application-level key can make a selected POST
operation safe to retry.

### 11.3 Proposed headers

  --------------------------------- ------------------------------------------------------------------------
  Header                            Purpose
  Authorization: Bearer \<token\>   Carries the access token when authentication is required
  Idempotency-Key: \<unique-key\>   Identifies one logical operation across retries; exact name to confirm
  Content-Type: application/json    Indicates the request body format
  Accept: application/json          Indicates the expected response format
  X-Request-Id: \<id\>              Supports tracing a request across services; exact header to confirm
  --------------------------------- ------------------------------------------------------------------------

### 11.4 Relevant HTTP status codes

  --------------------------- -------------------------------------- --------------------------------------------------------------------------
  Code                        Meaning                                Possible use
  200 OK                      Request succeeded                      Completed operation result returned, if contract chooses this for replay
  201 Created                 A resource was created                 First successful creation
  400 Bad Request             Malformed request                      Missing or malformed key, if classified as a client error
  401 Unauthorized            Authentication missing or invalid      No valid access token
  403 Forbidden               Caller is not allowed                  Caller lacks permission for the operation
  409 Conflict                Request conflicts with current state   Same key with different request or key already in progress, if selected
  422 Unprocessable Content   Request content is invalid             Valid syntax but invalid request values
  429 Too Many Requests       Rate limit exceeded                    Client sends too many requests
  500 Internal Server Error   Unexpected server failure              Unanticipated processing failure
  503 Service Unavailable     Service temporarily unavailable        Service cannot currently process the operation
  --------------------------- -------------------------------------- --------------------------------------------------------------------------

The exact status code for each case must be consistent with the shared
DWMS error contract. The implementation must also define whether
transient failures leave the key retryable and how the client is
instructed to retry.



### 11.5 OpenAPI specification (proposed contract fragment)

**Does Feature 20 need an OpenAPI specification?** Feature 20 does not normally
need a separate standalone API if it only adds idempotency behaviour to an
existing endpoint. However, the affected endpoint's authoritative OpenAPI
document should describe the idempotency header, its requirements, and the
relevant success and error responses. This allows client developers and
testers to use one agreed contract.

**Assessment of this document:** The original draft describes proposed HTTP
headers and status codes, but it does not contain an actual OpenAPI
specification (YAML or JSON). The fragment below fills that documentation
gap. It is an illustrative contract, not confirmation of the live DWMS API.
The IMP member must replace the example path, request schema, response
schema, security scheme and status-code choices with those in Feature 18 and
the implemented API before this document is marked final.

```yaml
openapi: 3.0.3
info:
  title: DWMS Waste Report API
  version: 1.0.0
  description: >
    Illustrative OpenAPI fragment showing how Feature 20 idempotency can be
    documented on the waste-report creation operation. Align with Feature 18.

paths:
  /api/v1/waste-reports:
    post:
      summary: Create a waste report
      description: >
        The Idempotency-Key identifies one logical creation operation.
        A client must reuse the same key when retrying that operation.
        A different logical operation must use a new key.
      operationId: createWasteReport
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Unique key generated by the client for one logical request.
            The key format, maximum length and scope must be confirmed by
            the implementation team.
          schema:
            type: string
            minLength: 1
            maxLength: 255
          example: "wr-create-7f8d2c1a"
        - in: header
          name: X-Request-Id
          required: false
          description: Optional correlation identifier, if supported.
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateWasteReportRequest"
      responses:
        "201":
          description: Waste report created for the first successful request.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/WasteReport"
        "200":
          description: >
            Previously completed result returned for a repeated request.
            Use only if the agreed API contract chooses 200 for replay;
            otherwise document the actual replay status.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/WasteReport"
        "400":
          description: Missing or malformed idempotency key, if classified as 400.
        "401":
          description: Authentication is missing or invalid.
        "403":
          description: Caller is not authorized to create the report.
        "409":
          description: >
            The key is already associated with a different request, or the
            operation is currently in progress, according to the agreed policy.
        "422":
          description: Request body is syntactically valid but fails validation.
        "429":
          description: Rate limit exceeded.
        "500":
          description: Unexpected server error.
        "503":
          description: Service or idempotency store is temporarily unavailable.

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateWasteReportRequest:
      type: object
      description: >
        Placeholder only. Replace with the authoritative Feature 18 request
        schema; do not treat these fields as the confirmed DWMS data model.
      properties:
        description:
          type: string
        location:
          type: object
          additionalProperties: true
      required:
        - description
        - location
    WasteReport:
      type: object
      description: Placeholder for the authoritative Feature 18 response schema.
      properties:
        id:
          type: string
        description:
          type: string
      required:
        - id
```

**OpenAPI decisions to finalize before merging:**

1. Confirm the real Feature 18 path and operation ID.
2. Reuse the exact Feature 18 request and response schemas; remove the
   illustrative schemas above.
3. Confirm whether the header is exactly `Idempotency-Key`, whether it is
   mandatory on this operation, its format and maximum length.
4. Confirm key scope (for example, authenticated user or tenant plus
   operation) and retention period. These are important behavioural rules;
   document them in the operation description or an accompanying API
   description because OpenAPI alone does not enforce them.
5. Confirm the exact status codes and response bodies for a replay, a
   different payload using an existing key, an in-progress request, and
   transient failures.
6. Add the fragment to the project's canonical OpenAPI file rather than
   maintaining a conflicting second API definition. If the project has no
   OpenAPI file yet, coordinate with IMP to establish its location and
   ownership.


## 12. Persistence and Consistency Considerations

The idempotency record and the business operation should be coordinated
so that a crash cannot leave a created report with no corresponding
idempotency outcome, or a completed idempotency record without the
intended report.

Where supported, use a database transaction to persist the business
result and the idempotency outcome atomically.

If the operation spans multiple services, define how retries and partial
failures are handled; do not assume a single database transaction covers
the entire distributed workflow.

Enforce uniqueness for the agreed key scope at the persistence layer,
not only through an application-level pre-check.

Use atomic reservation or locking so two concurrent requests cannot both
process the same new key.

Define recovery for records left in an IN_PROGRESS state after a process
crash.

Do not store more response data than is necessary to reproduce the
agreed result safely.

The exact database technology, transaction boundary, lock strategy and
recovery mechanism are implementation decisions that must be confirmed
with the IMP member.

## 13. Validation and Error Handling

The idempotency handler should validate the key and request before
relying on a stored result. The order of authentication, authorization,
request validation and idempotency lookup must be documented so that
replay does not bypass current security requirements.

Reject missing keys when the endpoint contract requires one.

Reject keys that exceed the agreed length or violate the allowed format.

Compare the request fingerprint when a key already exists.

Return a conflict for a key reused with a different request, according
to the approved error contract.

Handle in-progress requests consistently.

Define which failures are stored and replayed and which failures allow
the client to retry processing.

Return a consistent error envelope without exposing stack traces,
database details or secrets.

Include a request or correlation identifier where supported to help
troubleshoot failures.

A key design decision is whether validation failures are stored against
the key. The team should specify this explicitly. For example, a request
rejected before the business operation begins may be eligible for
correction and a new key, while a completed business operation must not
be repeated.

## 14. Security Considerations

Authenticate the caller before using caller identity to scope an
idempotency key.

Apply authorization checks to the requested resource and operation,
including when returning a stored response.

Derive tenant or user scope from trusted server-side authentication
context, not arbitrary request fields.

Prevent one tenant from reading or replaying another tenant\'s
idempotency result.

Avoid logging raw access tokens, secrets or unnecessary personal data.

Protect the idempotency store with the same access controls and
operational safeguards as other application data.

Consider limits on key length, request size and request frequency to
reduce abuse.

Do not allow an idempotency key to act as an authentication credential.

Define whether sensitive response fields are stored, redacted or
reconstructed during replay.

The authentication method and tenant-isolation rules must align with
Feature 12 and the DWMS security architecture.

## 15. Observability and Health Checks

Idempotency behaviour should be observable without exposing sensitive
request content.

Record whether a request is a first-time operation, a replay, a key
conflict or an in-progress duplicate.

Use correlation or request IDs to trace related attempts.

Monitor idempotency-store availability and latency.

Monitor the number of duplicate retries, key conflicts and stale
IN_PROGRESS records.

Provide an appropriate readiness check for dependencies required to
process idempotent operations.

Define behaviour when the idempotency store is unavailable; the system
should not silently bypass protection if doing so could create duplicate
business operations.

The exact metrics, health endpoints, alert thresholds and logging format
are to be confirmed by the implementation team.

## 16. Integration and Dependencies

  ---------------------------------------- ---------------------------------------------------------------------------- -------------------------------------------------------------------------------------------------------
  Feature / Component                      Relationship to Feature 20                                                   Coordination required
  Feature 18 -- Waste Report API           Provides the report-creation operation that may use idempotency protection   Confirm endpoint, request schema, success response and error contract
  Feature 12 -- JWT login and refresh      Provides authenticated identity used to scope requests                       Confirm trusted user and tenant identity claims and authorization expectations
  Feature 2 -- CI pipeline                 Supports automated validation of implementation and tests                    Ensure idempotency tests run in the project pipeline
  Feature 19 -- Photo Attach               May involve attachment operations associated with a report                   Decide whether photo upload requires its own idempotency behaviour or relies on report-level workflow
  Feature 21 -- PostGIS Schema & Seeding   May affect persistence and report creation transactions                      Coordinate database boundaries and resource identifiers
  API Gateway                              Routes requests and may forward headers                                      Ensure the idempotency header is preserved and not inconsistently rewritten
  Idempotency store                        Stores keys and operation outcomes                                           Confirm storage ownership, availability and retention policy
  ---------------------------------------- ---------------------------------------------------------------------------- -------------------------------------------------------------------------------------------------------

Feature 20 is expected to coordinate with Feature 18 and the
authentication dependency. The exact dependency order and readiness
requirements must be verified against the feature catalogue and
docs/architecture/ready-set.md once available.

## 17. Testing Considerations and Tester Procedure

### 17.1 Basic behaviour tests

Submit a valid request with a new idempotency key and verify that the
operation succeeds.

Repeat the same request with the same key and verify that a duplicate
resource is not created.

Verify that the repeated request returns the agreed original result.

Submit the same payload with a different key and verify that it is
treated as a new logical operation when permitted.

Submit a request without a key when the key is mandatory and verify the
expected error.

Submit a malformed or oversized key and verify validation behaviour.

### 17.2 Conflict and concurrency tests

Reuse an existing key with a different payload and verify the agreed
conflict response.

Send two simultaneous requests with the same key and same payload;
verify only one business operation is applied.

Send simultaneous requests with the same key but different payloads;
verify that only one request can claim the key and the other receives
the agreed conflict.

Verify that concurrent requests cannot bypass the database uniqueness
constraint.

### 17.3 Failure and recovery tests

Simulate a timeout after the server has completed the operation; retry
with the same key and verify no duplicate is created.

Simulate a failure before the business operation begins and verify the
documented retry behaviour.

Simulate a crash during processing and verify recovery of an IN_PROGRESS
record.

Simulate an idempotency-store outage and verify the service follows the
approved fail-safe policy.

Verify that expiry and cleanup do not remove active records.

Verify that a key behaves as documented after its retention period.

### 17.4 Security tests

Verify that one tenant cannot retrieve or replay another tenant\'s
result.

Verify that authentication is required where specified.

Verify that a caller cannot use a key to bypass authorization.

Verify that logs do not contain access tokens or sensitive payload data.

Verify that request headers are handled consistently through the API
Gateway.



### 17.5 Tester execution procedure

This procedure gives the TEST member a repeatable manual test sequence.
The same scenarios should be automated where the project test framework
allows. Execute against a local or designated test environment only, using
test credentials and test data.

#### A. Prerequisites and test setup

1. Obtain the deployed Feature 20 build and the approved Feature 18 API
   contract/OpenAPI document.
2. Confirm the exact create-report endpoint, required request fields,
   authentication method, idempotency header name and format, key scope,
   replay response, conflict response, in-progress response and retention
   period. Do not infer these values from the illustrative OpenAPI fragment.
3. Obtain a valid test user/token and, if applicable, a second user or tenant
   to verify isolation.
4. Prepare one valid waste-report request body and record its expected
   response schema.
5. Prepare a unique idempotency key for each new logical operation. Keep the
   key unchanged when repeating the same logical operation.
6. Use an API client such as Postman or the project's automated test client.
   Record the request, response status, response body, response headers,
   report identifier and relevant server/test logs for each case.
7. Ensure the tester can inspect the report records in the test database or
   through an authorized API so that duplicate creation can be detected.

#### B. Basic idempotency test

**Test 1 — First request with a new key**

- Send a valid authenticated POST request to the confirmed report-creation
  endpoint with a new `Idempotency-Key` and the prepared JSON body.
- Expected: the request succeeds according to the approved contract (the
  draft proposes `201 Created` for the first successful creation); one
  report is created and the response contains its identifier.
- Record the key and report identifier.

**Test 2 — Exact retry with the same key and same body**

- Resend the exact same request, including the same key and same body.
- Expected: no second report is created. The API returns the original
  result or the specifically documented replay response. Compare the report
  identifier and response semantics with Test 1.
- Verify in persistent storage/API that exactly one report exists for this
  logical operation.

**Test 3 — Same body with a different key**

- Send the same valid body using a new idempotency key.
- Expected: it is treated as a new logical operation if the business rules
  permit it; a second report may be created with a different identifier.
  This confirms that the system uses the key, not body equality alone, to
  identify a retry.

#### C. Validation and conflict tests

**Test 4 — Missing key**

- Omit the idempotency header.
- Expected: the documented missing-key error is returned if the endpoint
  requires the header; no report is created.

**Test 5 — Malformed or oversized key**

- Send an empty, invalid-format or over-limit key (using the limits confirmed
  by IMP).
- Expected: the documented validation error is returned; no unintended
  report is created.

**Test 6 — Same key with a different body**

- Reuse a key from a completed successful request, but change one or more
  business fields in the JSON body.
- Expected: the API returns the agreed conflict response (the draft proposes
  `409 Conflict`) and does not create or modify another report.

#### D. Concurrency test

**Test 7 — Two simultaneous requests with the same key and body**

- Prepare two identical requests with the same new key.
- Start them as close together as possible using a parallel runner or
  automated concurrency test.
- Expected: only one business operation is applied. The other request
  receives the agreed replay, in-progress or conflict response. Verify that
  only one report exists.

**Test 8 — Two simultaneous requests with the same key but different bodies**

- Start two requests concurrently using the same new key but different
  request bodies.
- Expected: at most one request claims and processes the key. The other
  receives the agreed conflict/in-progress response. The stored key must
  not be associated with two different outcomes.

#### E. Failure, recovery and expiry tests

**Test 9 — Client timeout after server completion**

- Cause the client to time out or interrupt receipt of the response after
  the server has completed the operation (use a controlled test setup).
- Retry with the same key and same body.
- Expected: the original result is returned and no duplicate report is
  created.

**Test 10 — Failure before business processing**

- Simulate a documented failure before the report operation begins.
- Retry with the same key according to the agreed failure policy.
- Expected: behaviour matches the contract: either the key remains
  retryable or the recorded failure is replayed. Record which outcome occurs.

**Test 11 — Interrupted/in-progress operation recovery**

- Use a controlled fault-injection or test hook to interrupt processing after
  the key is reserved but before completion.
- Retry and inspect the operation state.
- Expected: the system follows its documented in-progress and recovery
  policy; it must not create two reports or leave an unrecoverable stale
  reservation.

**Test 12 — Idempotency-store outage**

- In a controlled test environment, make the idempotency store unavailable.
- Submit a request.
- Expected: the service follows the approved fail-safe policy and does not
  silently bypass idempotency protection if that could create duplicates.

**Test 13 — Retention and expiry**

- Use a test-configured short retention period or an approved test clock.
- Verify that a key is treated as a duplicate during the retention window.
- Verify the documented behaviour after expiry and confirm cleanup does not
  remove an active/in-progress record.

#### F. Security and integration tests

**Test 14 — Authentication and authorization**

- Submit without a token, with an invalid token, and with a valid token
  lacking the required permission.
- Expected: the documented `401`/`403` responses are returned and no
  unauthorized report or replay result is exposed.

**Test 15 — User/tenant isolation**

- Create a result using User/Tenant A's credentials and key.
- Attempt to use or replay that key under User/Tenant B's credentials.
- Expected: User/Tenant B cannot retrieve, replay or interfere with A's
  idempotency result.

**Test 16 — Gateway header forwarding**

- Send the request through the normal API Gateway route.
- Verify that the idempotency header reaches the service unchanged and that
  retries through the gateway preserve the same logical key.
- Expected: gateway routing does not strip, replace or inconsistently rewrite
  the key.

**Test 17 — Sensitive data in logs**

- Execute a successful request and an error/replay request.
- Inspect application and gateway logs.
- Expected: access tokens, secrets and unnecessary sensitive payload data
  are not logged.

#### G. Test evidence and pass/fail recording

For every test, record:

- Test case ID and date/time.
- Build/version and environment.
- Endpoint and HTTP method.
- Test user/tenant (use non-sensitive test identifiers).
- Idempotency key (mask it if project policy requires).
- Request body or a safe test-data reference.
- Expected result and actual status code/body.
- Created report ID(s) and count of persisted records.
- Relevant correlation/request ID and log reference.
- PASS/FAIL and defect/ticket reference.

A test passes only when the observed behaviour matches the approved API
contract and the persistence check confirms that a repeated logical
operation has not created a duplicate. Mark a case **BLOCKED**, rather than
guessing, when an API decision or test-environment capability has not yet
been agreed or supplied.

#### H. Minimum release test gate

Before the TEST member signs off, the following must pass:

- First request succeeds and records its outcome.
- Exact retry returns the agreed result without duplicate creation.
- Same key with a changed payload is rejected as specified.
- Concurrent duplicate requests result in only one business operation.
- Failure/retry and in-progress recovery follow the agreed policy.
- Expiry/cleanup behaviour matches the retention policy.
- Authentication, authorization and tenant isolation are enforced.
- Automated tests run in the project CI pipeline.


## 18. Preliminary Acceptance Criteria

The authoritative API contract identifies which operations require
idempotency.

The key header name, format, maximum length and scope are documented.

A new valid request is processed and its outcome is recorded.

A repeated request with the same key and same request does not duplicate
the business operation.

A repeated key with a different request is handled using the agreed
conflict behaviour.

Concurrent requests using the same key cannot execute the operation more
than once.

The system defines and tests behaviour for in-progress and failed
operations.

The retention period and cleanup policy are documented and implemented.

Authentication and tenant isolation are enforced when looking up
idempotency records.

Automated tests cover the agreed success, retry, conflict, concurrency,
failure and expiry cases.

The documentation matches the implementation and authoritative API
contract.

These are preliminary criteria and must be aligned with the feature\'s
official definition of done.

## 19. Open Questions and Decisions to Confirm

Which exact API operations must support idempotency in Feature 20?

Is the proposed request header named exactly Idempotency-Key?

What key format and maximum length are allowed?

Is the key scoped per user, tenant, operation, endpoint or a
combination?

How is the request fingerprint calculated and which request fields are
included?

What happens when the same key is used with a different payload?

What response is returned while the first request is still in progress?

Does a replay return the original status code, headers and body, or a
defined replay response?

Which failures are stored and which failures permit retrying the
operation?

What is the idempotency key retention period?

What happens when an expired key is reused?

Which storage technology and uniqueness constraint will be used?

How are stale IN_PROGRESS records recovered?

How will the idempotency record and report creation be kept consistent?

What happens if the idempotency store is unavailable?

How are tenant isolation and authorization enforced for replayed
results?

Does Feature 19 photo attachment require separate idempotency keys?

Are MQTT telemetry messages included in Feature 20 or handled by a
separate deduplication mechanism?

Which metrics and health checks are required?

What are the final acceptance criteria and required automated tests?

## 20. How Group 4 Should Work Together

Feature 20 is divided into three complementary roles: implementation
(IMP), testing (TEST) and documentation (DOC). Each member owns a
distinct contribution while coordinating around one agreed feature
contract.

### 20.1 Role division

  -------------------- ------------------------------------------------------------------------------------- ------------------------------------------------------------------------
  Role                 Main responsibility                                                                   Expected first artefact within 48 hours
  IMP -- Implementer   Implements the idempotency mechanism and maintains its API or architecture contract   Implementation / contract change, as required by the project rules
  TEST -- Tester       Defines and verifies expected behaviour, including retries and concurrency            Failing test
  DOC -- Documenter    Documents the workflow, architecture decisions, integration and usage                 Tutorial outline containing headings only, if required by course rules
  -------------------- ------------------------------------------------------------------------------------- ------------------------------------------------------------------------

### 20.2 Confirmed branch names

  ----------------------- ---------------------------
  Role / purpose          Branch
  DOC -- Documentation    docs/obj1/idempotency-adr
  IMP -- Implementation   feat/obj1/idempotency
  TEST -- Testing         test/obj1/idemptency
  ----------------------- ---------------------------

The branch names above are reproduced as provided. In particular, the
testing branch spelling is \`idemptency\`; confirm with the repository
team whether this is intentional before creating or referencing it.

### 20.3 Recommended collaboration workflow

Verify that Feature 20 is in the ready set and that its dependencies are
satisfied.

Read the feature definition, architecture rules and relevant API
contracts.

Agree which endpoints and operations are covered by idempotency.

Have IMP confirm the key header, scope, fingerprint, storage,
concurrency and retention decisions.

Have TEST derive cases from the agreed contract, including simultaneous
requests and failure recovery.

Have DOC document confirmed behaviour and clearly label unresolved
decisions as TBD.

Review changes together and ensure the implementation, tests and
documentation describe the same behaviour.

Submit separate pull requests from the designated branches, following
the repository\'s review rules.

Update the guide whenever the API contract or implementation changes.

### 20.4 Practical responsibility for the DOC member

The DOC member should not present proposed technical details as
implemented facts. The first 48-hour artefact may be required to contain
headings only under the course rules; this fuller guide is a preliminary
design document for team discussion and should be aligned with the
official deliverable requirements.

## 21. Documentation Plan

Verify ready-set requirements and dependencies on the main branch.

Review the Feature 20 definition and the relevant Feature 18 API
contract.

Prepare the required documentation outline on docs/obj1/idempotency-adr.

Meet with the IMP member to confirm key format, scope, fingerprinting,
persistence, concurrency and retention decisions.

Coordinate with the TEST member to ensure the guide describes testable
expected behaviour.

Expand the outline into the Idempotency Architecture and Implementation
Guide.

Add links to the authoritative OpenAPI contract and architecture
decision record when available.

Review the guide after implementation and automated tests are available.

Mark the document as final only after team review and confirmation
against actual behaviour.

## 22. References

DWMS GitHub repository:
https://github.com/sas-bergson/Distributed-Waste-Management-System

Project README.md.

Project SUB_MODULES.md / feature catalogue.

Project CONTRIBUTING.md.

docs/architecture/ready-set.md (to be reviewed when available on main).

Feature 18 -- Waste Report API documentation and OpenAPI contract, when
available.

Feature 12 -- JWT login and refresh documentation.

Feature 2 -- CI pipeline documentation.

Feature 20 implementation and test branches: feat/obj1/idempotency and
test/obj1/idemptency.

## 23. Document Status

Preliminary Design and Documentation Guide -- For Group Review

This document is intended to support discussion and coordination among
the Group 4 IMP, TEST and DOC members for Feature 20 -- Idempotency. It
does not replace the authoritative API contract, architecture decision
record, implementation or automated tests. Any unconfirmed endpoint,
header, key format, scope, fingerprint algorithm, storage mechanism,
retention period, concurrency policy or error response must be validated
before implementation and publication as final project documentation.
