# DWMS – Feature 19: Photo Attachment
## Preliminary Design and API Contract Proposal

| Item | Details |
|---|---|
| Project | Distributed Waste Management System (DWMS) |
| Group | Group 4 – Locations |
| Objective | Objective 1 – Waste Location Reporting |
| Feature | 19 – Photo Attach |
| Role | Documentation (DOC) |
| Planned DOC branch | `docs/obj1/photo-guide` |
| Assigned service | Dedicated `photo-svc` |
| Deployment | Multi-replica service with managed S3 storage (`M+MS S3`) |
| Dependency | Feature 18 – Waste Report API |
| Expected DOC deliverable | Photo Attachment Guide tutorial |
| Status | Preliminary draft – for group review |
| Version | 0.2 |
| Date | 14 December 2026 |

> **Status note:** This is a proposal for discussion between the IMP, TEST and DOC members. The assignment confirms `photo-svc`, multi-replica deployment, managed S3 storage and Feature 18 as a dependency. Routes, schemas, authentication rules, upload limits, MIME types, metadata persistence and provider-specific storage settings are not confirmed implementation facts. They must be checked against the repository and the IMP member's OpenAPI contract.

---

## 1. Introduction

### 1.1 Purpose

This document describes the proposed design and expected behaviour of Feature 19 – Photo Attachment. It is intended to guide the developer implementing `photo-svc`, the tester validating its behaviour and the documenter preparing the Photo Attachment Guide.

It covers the feature scope, actors, architecture, proposed API operations, data requirements, object storage, validation, security, errors, testing and integration with Feature 18 – Waste Report API.

### 1.2 Project background

DWMS collects, manages and visualises information about waste locations. Objective 1 focuses on waste-location reporting from sources such as citizens and field agents. A photo can provide additional visual evidence about a reported waste situation.

Feature 18 owns the waste-report capability. Feature 19 adds a dedicated capability for attaching and managing photos associated with those reports.

### 1.3 Feature description

Feature 19 handles photo files associated with waste reports. It is assigned to a dedicated service named `photo-svc`, deployed as a multi-replica service and integrated with managed S3 object storage.

The feature depends on Feature 18. The expected relationship is that each attachment is associated with a waste report through `report_id`. The exact API contract and the way the photo service verifies a report reference must be agreed with the Feature 18 implementation team.

## 2. Objectives

The proposed objectives are to:

- Provide a dedicated service for managing photos associated with waste reports.
- Allow authorised callers to upload photos for eligible reports.
- Allow authorised callers to list photos associated with a report.
- Allow authorised callers to delete an attachment, subject to agreed deletion rules.
- Associate each photo with its report using `report_id`.
- Store photo objects using the assigned managed S3 storage.
- Apply agreed file validation and upload restrictions.
- Enforce the project's authentication, authorisation and tenant-isolation rules.
- Provide a service health check and appropriate error handling.
- Support testing and integration with Feature 18 without violating service boundaries.

Exact routes, schemas and policy values remain subject to confirmation.

## 3. Scope

### 3.1 In scope

- Dedicated `photo-svc`.
- Uploading a photo for an eligible waste report.
- Listing photos associated with a specified report.
- Deleting a photo attachment, subject to authorisation and retention rules.
- Associating photo metadata with `report_id`.
- Storing and retrieving photo objects through managed S3 storage.
- Validating files against agreed MIME-type and size restrictions.
- Enforcing tenant isolation and access control.
- Providing a health endpoint and handling operational errors.
- Documenting the agreed API contract and developer instructions.

### 3.2 Out of scope or dependent on other features

- Creating and submitting the waste report itself – Feature 18.
- Waste-report idempotency – Feature 20.
- PostGIS schema and geographical data – Feature 21.
- MQTT ingestion – Feature 22.
- Report staleness and TTL – Feature 23.
- General user-profile photo management.
- Image-based waste classification, unless separately approved.

The photo service must not own the waste-report record or directly access Feature 18's private database. Cross-service communication must use an approved interface.

## 4. Actors and Responsibilities

| Actor / component | Responsibility |
|---|---|
| Citizen or field agent | May provide a photo as evidence for a waste report, subject to access rules. |
| Waste Report API (Feature 18) | Owns waste-report submission and report data. |
| Photo Service (`photo-svc`) | Handles photo attachment operations and coordinates object storage. |
| Managed S3 storage | Stores photo objects. Provider and configuration are to be confirmed. |
| Gateway / authentication components | Provide approved request routing and identity/access context. |
| Tenant / authorisation components | Define which users or services may access reports and attachments. |
| IMP member | Implements the feature and maintains the authoritative OpenAPI contract. |
| TEST member | Tests upload, listing, deletion, validation, isolation and operations. |
| DOC member | Maintains the Photo Attachment Guide and documents verified behaviour. |

Exact actor permissions must be confirmed with the security and implementation teams.

## 5. Proposed High-Level Architecture

### 5.1 Service overview

The feature catalogue assigns Feature 19 to `photo-svc`, with multi-replica deployment and managed S3 storage (`M+MS S3`). The photo service owns photo operations; Feature 18 remains responsible for waste-report data.

The services should communicate through an agreed service interface rather than sharing or directly accessing each other's databases. The assignment does not confirm a specific S3 vendor, bucket, endpoint or region.

### 5.2 Conceptual photo attachment flow

The following is a logical flow for discussion, not a claim about the final implementation sequence:

```text
+------------------------+
| Client / Report UI     |
+-----------+------------+
            |
            | Photo request + report reference
            v
+------------------------+
| Gateway / Auth Layer   |
+-----------+------------+
            |
            v
+------------------------+
| Photo Service          |
| photo-svc              |
+------+-------------+---+
       |             |
       |             | Store / retrieve photo object
       v             v
+----------------+  +----------------------+
| Feature 18     |  | Managed S3           |
| Report         |  | Object Storage       |
| Reference      |  +----------------------+
| Validation     |
+----------------+
       |
       v
+------------------------+
| Photo metadata and     |
| report_id association  |
+------------------------+
```

The metadata persistence mechanism, report-validation interface and object-access strategy remain open decisions.

### 5.3 Integration with Feature 18

Feature 18 is the declared dependency. A photo attachment must be linked to the relevant report through `report_id`.

The teams must agree on how `photo-svc` verifies that a report exists, whether verification uses an internal API, what happens when a report is inaccessible, and which component owns photo metadata. The photo service must not assume ownership of Feature 18's report data.

## 6. Functional Requirements

| ID | Proposed requirement |
|---|---|
| FR-01 | The service shall provide an approved operation to upload a photo for a waste report. |
| FR-02 | The service shall validate the report reference and uploaded-file information. |
| FR-03 | The service shall verify the report association through the agreed Feature 18 integration. |
| FR-04 | The service shall store accepted photo objects using managed S3 storage. |
| FR-05 | The service shall retain or access metadata needed to identify a photo and associate it with a report. |
| FR-06 | The service shall provide an operation to list photos associated with a report. |
| FR-07 | The service shall provide an operation to delete a photo, subject to the approved policy. |
| FR-08 | The service shall enforce authentication, authorisation and tenant-isolation rules. |
| FR-09 | The service shall reject files that do not meet agreed restrictions. |
| FR-10 | The service shall return consistent success and error responses. |
| FR-11 | The service shall expose the agreed health-check endpoint. |
| FR-12 | The API contract shall be documented in OpenAPI before or alongside implementation. |

These are proposed requirements and must be reconciled with the official feature definition.

## 7. Data Requirements

The following fields are candidates, not a confirmed database schema.

| Field | Proposed type | Purpose | Status |
|---|---|---|---|
| `photo_id` | UUID or project-approved identifier | Identifies an attachment. | Exact type to confirm |
| `report_id` | Same type as Feature 18 | Links the photo to a report. | Required association |
| `object_key` | String | Identifies the object in S3. | Format to confirm |
| `mime_type` | String / media type | Records the accepted media type. | Allowlist to confirm |
| `file_size` | Integer | Records file size in bytes. | Limit/representation to confirm |
| `original_filename` | String | Retains submitted filename if required. | Optional; confirm |
| `uploaded_at` | ISO 8601 datetime | Records upload time. | Format/source to confirm |
| `tenant_id` / tenant context | Project-approved identifier/context | Supports tenant-scoped access. | Representation to confirm |
| `uploaded_by` | Project-approved identifier | Records the actor, if audit requires it. | To confirm |

The team must decide which metadata is persisted and which service owns it. The `report_id` type and format must match Feature 18.

## 8. Proposed REST API Operations

The feature is expected to support upload, list and delete. The routes below are proposals for discussion, not confirmed endpoints.

### 8.1 Proposed endpoint summary

| Method | Proposed endpoint | Purpose | Proposed success |
|---|---|---|---|
| `POST` | `/v1/api/locations/{report_id}/photos` | Upload a photo for a report | `201 Created` |
| `GET` | `/v1/api/locations/{report_id}/photos` | List photos for a report | `200 OK` |
| `DELETE` | `/v1/api/photos/{photo_id}` | Delete a photo attachment | `204 No Content` |

**Contract decision required:** confirm the base path and whether the photo resource is nested under `/locations`, `/reports` or another project resource. Do not implement these routes until the IMP member confirms them in OpenAPI.

### 8.2 Upload a photo

The upload operation should allow an authorised caller to submit a photo associated with an eligible report.

**Illustrative request if multipart upload is selected:**

```http
POST /v1/api/locations/{report_id}/photos HTTP/2
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: multipart/form-data; boundary=<generated-boundary>
```

The request is expected to identify the target `report_id`, the photo file and any required metadata. The team must decide whether upload uses multipart form data, presigned S3 URLs or another approved mechanism. The example above applies only if multipart upload is selected.

**Illustrative success response:**

```http
HTTP/2 201 Created
Content-Type: application/json
```

```json
{
  "photo_id": "photo-123",
  "report_id": "report-456",
  "mime_type": "image/jpeg",
  "file_size": 245760,
  "uploaded_at": "2026-12-14T10:30:00Z"
}
```

All identifiers and values are fictional examples. The final response fields, identifier format, timestamp format and object-access reference must be agreed with the IMP member.

At a logical level, the service validates the request and file, verifies the report association through the agreed Feature 18 integration, stores the object in managed S3 storage and records metadata for later operations. Exact ordering and failure recovery remain implementation decisions.

### 8.3 List photos for a report

The list operation should return attachments associated with a specified `report_id`, subject to the caller's permissions and tenant boundary.

**Illustrative request:**

```http
GET /v1/api/locations/{report_id}/photos HTTP/2
Authorization: Bearer <access_token>
Accept: application/json
```

**Illustrative response:**

```http
HTTP/2 200 OK
Content-Type: application/json
```

```json
{
  "items": [
    {
      "photo_id": "photo-123",
      "report_id": "report-456",
      "mime_type": "image/jpeg",
      "file_size": 245760,
      "uploaded_at": "2026-12-14T10:30:00Z"
    }
  ],
  "total": 1
}
```

This is an example only. The final contract must define pagination and returned metadata. The service must not expose permanent storage credentials or unrestricted bucket access. The team must decide whether image viewing uses a time-limited signed URL, a service download route or another approved mechanism.

### 8.4 Delete a photo

The delete operation should allow an authorised caller to remove an attachment according to the project's retention and deletion rules.

**Illustrative request:**

```http
DELETE /v1/api/photos/{photo_id} HTTP/2
Authorization: Bearer <access_token>
Accept: application/json
```

**Proposed success response:**

```http
HTTP/2 204 No Content
```

The service must verify that the photo exists and that the caller may delete it. The team must define hard-delete versus soft-delete behaviour, object/metadata removal and handling of partial failures.

### 8.5 API contract decisions

Before implementation, agree on final routes, methods, request and response schemas, upload mechanism, required headers, authentication, file restrictions, pagination, retrieval strategy, deletion semantics and status codes.

The authoritative API definition should be maintained in OpenAPI. This proposal must not become a conflicting second source of truth.

## 9. HTTP and REST Communication

### 9.1 Request structure

An HTTP request generally contains a request line, headers, a blank line and an optional body. A multipart upload sends the file as a multipart form field. A presigned-upload approach may instead require a separate request to obtain upload instructions before sending the file to the approved storage endpoint. The final approach must be confirmed.

### 9.2 HTTP methods

| Method | Meaning | Proposed Feature 19 use | General property |
|---|---|---|---|
| `GET` | Retrieve a resource | List a report's photos | Safe and idempotent |
| `POST` | Create a resource or submit an action | Create a photo attachment | Not idempotent by default |
| `DELETE` | Delete a resource | Delete a photo, if permitted | Idempotent when correctly implemented |

GET must not change system state. Upload and deletion are state-changing operations.

### 9.3 Important headers

| Header | Purpose |
|---|---|
| `Authorization: Bearer <token>` | Carries credentials if required by the approved authentication design. |
| `Accept: application/json` | Indicates that the client expects a JSON response. |
| `Content-Type: multipart/form-data` | Indicates a multipart upload, if selected. |
| `Content-Type: application/json` | Indicates a JSON request body where applicable. |
| `X-Request-Id: <id>` | May support request tracing if this is the project convention. |

Final required headers must follow shared DWMS API and gateway conventions. Clients must not be allowed to impersonate trusted identity or tenant metadata through arbitrary headers.

### 9.4 Candidate HTTP status codes

| Code | Meaning | Possible Feature 19 use |
|---|---|---|
| `200 OK` | Request succeeded | Photo list returned |
| `201 Created` | Resource created | Photo attachment created |
| `204 No Content` | Success without response body | Approved deletion |
| `400 Bad Request` | Request is malformed | Missing or malformed request data |
| `401 Unauthorized` | Authentication missing or invalid | Invalid credentials, if required |
| `403 Forbidden` | Caller is authenticated but not allowed | Insufficient permission |
| `404 Not Found` | Resource does not exist or is not visible | Unknown photo/report, per disclosure policy |
| `413 Content Too Large` | Payload is too large | Upload exceeds agreed limit |
| `415 Unsupported Media Type` | Media type is unsupported | Disallowed file type |
| `422 Unprocessable Content` | Request is valid structurally but content is invalid | Invalid file/report reference, if selected |
| `429 Too Many Requests` | Rate limit exceeded | Too many requests |
| `500 Internal Server Error` | Unexpected server failure | Unhandled service error |
| `503 Service Unavailable` | Service temporarily unavailable | Service or dependency unavailable |
| `504 Gateway Timeout` | Upstream request timed out | Service integration timeout |

These are candidate codes, not a final mapping. The final error mapping must follow the shared DWMS API contract.

### 9.5 Upload retries and duplicate requests

A client may retry an upload if a network connection fails or the response is lost. A repeated request could create duplicate attachments unless safe retry behaviour is defined.

The team should decide whether Feature 19 requires idempotency, whether it reuses a shared project mechanism, and the key scope and retention policy. Feature 20 concerns waste-report idempotency, but that assignment alone does not confirm that photo uploads are covered.

## 10. OpenAPI and Contract-First Development

The IMP member should maintain the authoritative OpenAPI specification. The TEST member should derive tests from the agreed contract. The DOC member should use the contract to prepare accurate usage instructions.

The OpenAPI contract should define:

- API title and version.
- Upload, list and delete paths and methods.
- Path parameters, including report and photo identifiers.
- Upload content type and request schema.
- Success and error response schemas.
- Authentication requirements.
- File-size and media-type constraints once agreed.
- Retrieval strategy, if photo viewing is included.

Do not maintain a separate, conflicting schema in the tutorial. When the OpenAPI contract changes, the tutorial and tests should be reviewed.

## 11. Report Linkage and Metadata Management

### 11.1 Report ID association

Each photo must be associated with a waste report using `report_id`. The service should validate the reference through the agreed Feature 18 integration and ensure that the report and photo belong to the same authorised tenant context where multi-tenancy applies.

The exact identifier type and validation contract must match Feature 18. The photo service must not invent a different report identifier format.

### 11.2 Metadata ownership

The team must decide where photo metadata is stored and which service owns it. The assignment confirms the dedicated photo service and S3 allocation, but does not establish a database technology or schema.

The service needs sufficient metadata to identify an attachment, link it to a report and locate its stored object.

### 11.3 Consistency and recovery

The object and metadata may be stored in different systems. The implementation must define what happens if one operation succeeds and another fails, including:

- Object upload succeeds but metadata persistence fails.
- Metadata is created but object upload fails.
- Object deletion succeeds but metadata deletion fails.
- A client retries after a timeout when the original operation may have completed.

The team should define a recovery or reconciliation strategy for orphaned objects and stale metadata. Do not assume a particular transaction or compensation mechanism until implementation confirms it.

## 12. Object Storage

### 12.1 Managed S3 storage

The Feature 19 assignment specifies managed S3 storage. The service should use the approved S3 integration for photo objects.

The assignment does not confirm a specific vendor or deployment such as MinIO. Provider, bucket, endpoint, region, encryption, lifecycle settings and credentials must be verified from implementation configuration.

### 12.2 Object naming and credentials

The implementation should use a predictable, collision-resistant object-key strategy. Object keys should not rely only on a user-supplied filename. The exact key format must be selected by the implementation team.

Storage credentials must remain server-side, use the approved secrets mechanism and never be embedded in source code or exposed in client responses.

### 12.3 Upload and retrieval responsibilities

At a high level:

1. The service receives or coordinates an authorised upload.
2. It validates the file and report association.
3. The photo object is written to managed S3 storage.
4. Metadata and the `report_id` association are recorded.
5. An authorised list/retrieval request resolves the attachment to the approved object-access mechanism.

Exact ordering and failure recovery must be confirmed.

### 12.4 Multi-replica considerations

Because the service is multi-replica, durable photo objects should use managed S3 storage rather than one replica's local filesystem as the permanent source of truth. Tests should verify that a request handled by one replica can access the attachment later when another replica handles the request.

## 13. Validation and Upload Restrictions

### 13.1 Supported media types

The service should accept only project-approved image media types. It should validate the actual content rather than blindly trusting the filename extension or client-provided MIME header.

**To confirm:** the explicit MIME allowlist (for example, JPEG, PNG or WebP) and whether file-signature inspection is required.

### 13.2 Maximum file size

The service should enforce a maximum upload size to protect application resources, network capacity and storage usage.

**To confirm:** maximum size per photo, total-size or photo-count limit per report, and any image-dimension restriction or normalisation.

No numerical limit is asserted because the assignment information does not establish one.

### 13.3 Validation cases

The implementation should define handling for:

- Missing or empty files.
- Unsupported media types.
- Files exceeding the configured size.
- Mismatches between extension, declared MIME type and detected content.
- Malformed or unreadable image content.
- Invalid or inaccessible `report_id`.
- Unexpected or unsafe filenames.

Final validation behaviour and error format must be agreed with the implementation and testing teams.

## 14. Tenant Isolation and Security

The service must apply the DWMS tenant-isolation model. A caller authorised for one tenant must not be able to list, retrieve or delete another tenant's attachments by changing a report ID, photo ID or object reference.

Security considerations:

- Derive tenant context from a trusted authenticated request context, not an untrusted client value alone.
- Verify that the target report belongs to the caller's permitted tenant.
- Apply authorisation checks to upload, list and delete.
- Do not use guessable object references as the only access-control mechanism.
- Keep storage credentials and internal configuration out of client responses.
- Validate files before storing or making them available.
- Avoid sensitive information in error messages and logs.
- Use the approved secrets-management process.
- Decide whether malware scanning or additional content inspection is required.

**To confirm:** tenant identity source, enforcement middleware, permission matrix, authentication mechanism, token format and storage-level isolation requirements.

## 15. Error Response Proposal

The API should return understandable errors without exposing credentials, object keys, stack traces or infrastructure details.

Illustrative response:

```json
{
  "error": {
    "code": "UNSUPPORTED_MEDIA_TYPE",
    "message": "The uploaded file type is not supported.",
    "details": [
      {
        "field": "file",
        "issue": "The media type is not in the approved allowlist."
      }
    ],
    "request_id": "req-01JEV8M9Q3EXAMPLE"
  }
}
```

This is an example only. The final error envelope must follow the shared DWMS contract if one exists.

| Scenario | Expected handling | Status |
|---|---|---|
| Missing `report_id` | Reject as invalid. | To confirm |
| Unknown or inaccessible report | Reject according to lookup and authorisation rules. | To confirm |
| Missing or empty file | Reject upload. | To confirm |
| Unsupported media type | Reject file. | To confirm |
| File exceeds size limit | Reject file. | Limit/status to confirm |
| Unauthenticated request | Deny access according to auth design. | To confirm |
| Insufficient permission / tenant mismatch | Deny without disclosing another tenant's data. | To confirm |
| Photo does not exist | Return agreed not-found response. | To confirm |
| S3 unavailable | Return controlled service error and log safely. | To confirm |
| Metadata persistence failure | Apply agreed recovery strategy. | To confirm |
| Unexpected failure | Return generic server error and retain protected diagnostics. | To confirm |

## 16. Service Health and Operational Behaviour

### 16.1 Health check

The repository's service guidance requires a dedicated service to have its own health check. The project contribution guidance identifies `GET /healthz` as the service health-endpoint convention.

The implementation should expose the agreed health endpoint for `photo-svc`. Whether it also verifies S3 connectivity must be decided by the implementation team. Liveness and readiness checks may have different responsibilities.

### 16.2 Logging and monitoring

Logs should help diagnose upload, listing, deletion, validation and storage failures. They must not contain storage secrets, authentication tokens, full file contents or unnecessary personal information.

The implementation team should confirm logging format, request/correlation ID propagation, metrics and alerting expectations. No specific monitoring stack is asserted here.

## 17. Testing Considerations

The TEST and IMP members should derive final tests from the agreed contract.

### 17.1 Upload tests

- Upload an allowed image for a valid, accessible report.
- Attempt upload with a missing `report_id`.
- Attempt upload for a nonexistent or inaccessible report.
- Attempt upload with an unsupported media type.
- Attempt upload above the agreed size limit.
- Attempt upload with an empty or malformed image.
- Verify a successful upload can subsequently be listed.
- Verify behaviour when S3 or metadata persistence fails.

### 17.2 Listing tests

- List photos for a report with attachments.
- List photos for a report with no attachments.
- Attempt to list photos outside the caller's tenant or permissions.
- Verify pagination if included in the contract.
- Verify that responses do not expose credentials or internal storage details.
- Verify the approved image retrieval mechanism, if applicable.

### 17.3 Deletion tests

- Delete an existing attachment with sufficient permission.
- Attempt to delete a nonexistent attachment.
- Attempt to delete another tenant's attachment.
- Verify behaviour when object deletion or metadata update fails.
- Verify retry behaviour according to the agreed policy.

### 17.4 Operational and integration tests

- Verify the health endpoint.
- Verify integration with Feature 18's report-reference contract.
- Verify interaction with configured S3 storage.
- Verify multiple replicas can handle requests without relying on local instance storage for durable objects.
- Verify tenant isolation across upload, list and delete.
- Verify logs and errors do not expose secrets.

These are proposed scenarios. Final assertions and expected status codes must come from the implemented contract.

## 18. Integration and Dependencies

| Feature / component | Relationship to Feature 19 |
|---|---|
| Feature 18 – Waste Report API | Declared dependency; supplies the report context to which photos are attached. |
| `photo-svc` | Dedicated service responsible for photo attachment operations. |
| Managed S3 storage | Assigned managed storage dependency for photo objects. |
| Gateway / authentication | Provides approved routing and identity/access context. Exact integration to confirm. |
| Tenant / authorisation components | Provide rules preventing cross-tenant access. Exact integration to confirm. |
| Feature 20 – Idempotency | May be relevant to retry-safe uploads only if the shared design explicitly includes photo operations. |

Cross-service communication must follow repository architecture rules. The photo service must not directly read or write the Feature 18 database.

## 19. Preliminary Acceptance Criteria

Feature 19 may be considered ready for review when:

1. The final OpenAPI contract defines the approved upload, list and delete operations.
2. An authorised caller can upload an allowed photo for a valid, accessible report.
3. The photo is stored using the assigned managed S3 integration.
4. The attachment is associated with the correct `report_id`.
5. An authorised caller can list photos associated with a report.
6. An authorised caller can delete an attachment according to the approved policy.
7. Invalid files and report references are rejected using the agreed error contract.
8. Authentication, authorisation and tenant isolation are enforced.
9. The health endpoint behaves as agreed.
10. Tests cover success, failure, security and integration scenarios.
11. Multi-replica operation does not depend on one replica's local filesystem for durable photo storage.
12. Documentation matches the implementation and OpenAPI specification.

These criteria are preliminary and must be aligned with the official definition of done.

## 20. Open Questions and Decisions to Confirm

Resolve these points with the IMP, TEST, Feature 18, gateway/authentication, storage and architecture members:

1. What are the exact upload, list and delete paths and HTTP methods?
2. Will uploads use multipart requests, presigned URLs or another mechanism?
3. What request and response schemas will each operation use?
4. What is the exact `report_id` type, and how will `photo-svc` verify a report?
5. Which MIME types are allowed?
6. What is the maximum file size and any per-report photo count/total-size limit?
7. Will the service inspect file signatures or perform image processing?
8. Which S3 provider, bucket, endpoint and object-key convention will be used?
9. How will photo metadata be persisted, and which service owns it?
10. How are authentication and service-to-service authorisation enforced?
11. How is tenant context derived and checked?
12. Does listing return signed URLs, a service download route or another reference?
13. What are signed URL expiry and access-control rules, if applicable?
14. What are deletion and retention rules, including partial-failure recovery?
15. What health-check behaviour is required, and does readiness include S3 checks?
16. Which error codes, response schemas, logging fields and metrics are required?
17. Does Feature 19 use idempotency for upload retries?
18. Are malware scanning, image dimension checks or normalisation required?

Until confirmed, these sections must remain marked as preliminary.

## 21. How Group 4 Should Work Together

### 21.1 Role division

| Role | Main responsibility | Expected first artefact |
|---|---|---|
| IMP – Implementer | Implements `photo-svc` and maintains its OpenAPI specification. | OpenAPI specification change |
| TEST – Tester | Writes tests expressing expected behaviour. | A failing test |
| DOC – Documenter | Writes the tutorial, relevant ADR documentation and docstrings. | Tutorial outline containing headings only |

Each role has its own branch, pull request, reviewer and merge. Members should coordinate but retain separate responsibilities.

### 21.2 Recommended collaboration workflow

1. Confirm Feature 19 is in the repository's ready set and the Feature 18 dependency is satisfied according to course rules.
2. Agree on the feature boundary: Feature 18 owns report creation/data; Feature 19 owns photo attachment operations.
3. Agree on the API contract. IMP proposes routes and schemas in OpenAPI; TEST checks testability; DOC checks that the contract can be explained.
4. Agree on storage and metadata ownership.
5. Agree on authentication, authorisation, tenant checks, MIME types, size limits and deletion rules.
6. Work in parallel on separate responsibilities.
7. Review one another's work and mark unresolved decisions as TBD rather than inventing requirements.
8. Use separate branches and PRs according to repository rules.
9. Update documentation and tests when the agreed contract changes.

### 21.3 Role coordination

- **IMP:** confirms endpoints, schemas, validation, authentication, report integration and S3 behaviour; maintains OpenAPI.
- **TEST:** prepares positive, negative, authorisation, validation, tenant-isolation, storage and integration tests.
- **DOC:** explains how to use photo attachment operations, documents verified examples and errors, maintains the guide and identifies unresolved decisions.
- **All members:** agree on scope, communicate blockers and avoid contradictory assumptions.

### 21.4 First 48-hour DOC deliverable

This detailed proposal supports team discussion, but it is not necessarily the official first 48-hour DOC artefact. If the course rule requires a tutorial outline containing headings only, submit that outline separately first. Expand it into the full guide after reviewing the IMP member's OpenAPI contract.

## 22. Documentation Plan

1. Prepare the tutorial outline with headings only, as required by the first-artefact rule.
2. Review the IMP member's OpenAPI contract and confirm examples match it.
3. Confirm the Feature 18 report-reference contract.
4. Confirm upload mechanism, S3 configuration, metadata ownership and security rules.
5. Expand the outline into the Photo Attachment Guide, covering prerequisites, upload, listing, deletion, errors and verification.
6. Link to the OpenAPI specification, architecture decisions and related features.
7. Update the guide after implementation and tests are reviewed.
8. Run the repository's strict MkDocs build before requesting review.

## 23. References

- DWMS GitHub repository: `https://github.com/sas-bergson/Distributed-Waste-Management-System`
- Project `README.md`.
- Project `SUB_MODULES.md` / feature catalogue – Feature 19 assignment, service type, deployment, dependency and DOC role deliverable.
- Project `CONTRIBUTING.md` – service architecture and health-check conventions.
- `docs/CONTRIBUTING-docs.md` – documentation structure, style and validation requirements.
- Feature 18 – Waste Report API design document, supplied as the structural and integration reference for this proposal.

## 24. Document Status

**Preliminary Design and API Contract Proposal – For Group Review**

This document establishes the proposed scope and documentation structure for Feature 19. It must be updated against the actual `photo-svc` implementation, authoritative API contract, storage configuration and security rules before being treated as final developer documentation.

Any endpoint, schema, MIME allowlist, file-size limit, provider-specific storage setting, authentication claim, tenant policy or upload workflow not yet confirmed by the implementation team must remain explicitly marked as **To confirm**.
