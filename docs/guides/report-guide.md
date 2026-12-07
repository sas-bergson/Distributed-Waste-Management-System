# Waste Report API: submit and manage waste reports (Feature 18)

Every waste report in DWMS enters the system through the Location Reporting Service (`locations`). This tutorial walks you through its API from a client's point of view: you start the service on your machine, get an access token, submit a report, find it again, and update it without overwriting someone else's change.

The guide follows the 18/IMP contract [`docs/api/locations.yaml`](../api/locations.yaml) (version 0.2.0, PR #95). If the guide and the contract ever disagree, the contract wins.

## Who this tutorial is for

- Developers of the citizen and field-agent app (Feature 43, report form and offline mode) who call this API.
- Testers of Feature 18 (18/TEST) who want to try every endpoint by hand.
- Any student joining the project. You only need a terminal and basic HTTP knowledge (methods, headers, status codes).

## What you will learn

- How to start the Location Reporting Service locally and check that it is healthy.
- How to get a development access token, and what each role is allowed to do.
- How to submit, list, filter, page through, read and update waste reports.
- How `ETag` and `If-Match` prevent lost updates when two people edit the same report.
- How to read error responses, why another district's report answers `404`, and which calls are safe to retry.

## Before you start

### Prerequisites

- Python 3.11 or newer.
- Docker, to run a PostGIS database (or any PostgreSQL server with PostGIS).
- `curl`. On Windows, run every command in **Git Bash**, which includes `curl`; PowerShell does not understand `export` or `$(...)` the same way.
- A clone of the repository that contains `services/locations` (added by 18/IMP in PR #95).

### Key terms

| Term | Meaning |
|---|---|
| Report | One observation of waste at a position: where, how much, what kind, and its status. |
| Amount bucket | Estimated fill or volume: `empty` (0–10 %), `low` (11–40 %), `moderate` (41–70 %), `high` (71–90 %), `overflow` (more than 90 %). It drives the map colours. |
| Waste type | `household`, `plastic`, `organic`, `construction`, `electronic`, `hazardous`, `mixed` or `other`. |
| Status | Where the report is in its life: `open`, `collection_requested`, `collected` or `invalid`. |
| District (`tenant_id`) | The administrative area a user belongs to. It comes from the user's token, and every report belongs to its reporter's district. |
| Access token | A signed JWT that proves who you are (`sub`), your role (`role`) and your district (`tenant_id`). |
| `ETag` / version | The report's version number, sent back in `If-Match` when you update it. |
| Problem Details | The standard JSON error format used by every endpoint (RFC 9457). |
| Cursor | An opaque value that points to the next page of a list. |

## Step 1: Start the Location Reporting Service locally

You will run two things: a PostGIS database in Docker, and the service itself with Python. Keep two terminals open: one for the service, one for your requests.

### Start a PostGIS database

```bash
docker run -d --name dwms-postgis \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=dwms \
  -p 5432:5432 postgis/postgis:16-3.4
```

These values match the service's default `DATABASE_URL` (`postgresql+psycopg://postgres:postgres@localhost:5432/dwms`). Next time, `docker start dwms-postgis` is enough.

### Install the service

```bash
cd services/locations
python -m venv .venv
source .venv/Scripts/activate    # Windows (Git Bash)
# source .venv/bin/activate      # Linux or macOS
pip install -e ".[dev]"
```

### Create the development key pair

Until the Auth service (Feature 12) runs, you sign your own tokens with a local key pair. Run the token script once:

```bash
python scripts/dev_token.py
```

The first run prints `Created a dev key pair in …/.dev-keys`, then a token. The keys stay in `services/locations/.dev-keys/`, which is ignored by Git. Never commit them.

### Create the table and start the service

```bash
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/dwms
export AUTH_PUBLIC_KEY="$(cat .dev-keys/public.pem)"
alembic upgrade head
uvicorn app.main:app --port 8001
```

`alembic upgrade head` creates the `locations` schema and the `waste_reports` table. `AUTH_PUBLIC_KEY` tells the service to trust tokens signed with your development key. Leave this terminal running.

In your **second terminal**, go to `services/locations` and activate the virtual environment again (`source .venv/Scripts/activate`). All the next commands run there.

> Tip: while the service runs, <http://localhost:8001/docs> shows an interactive page of the API. Click **Authorize**, paste a token from Step 3, and you can try every call from the browser.

## Step 2: Check that the service is healthy (`GET /healthz`)

```bash
curl -i http://localhost:8001/healthz
```

```json
{"status": "ok", "service": "locations", "database": "reachable"}
```

`200` means the service and the database are both up. If the database is down, you get `503` with `"status": "degraded"` and `"database": "unreachable"`. This is the only endpoint that needs no token; Docker Compose and Kubernetes use it as a health probe.

## Step 3: Get an access token

Every call to `/reports` needs the header `Authorization: Bearer <access token>`. In production the token comes from the Auth service (Feature 12) and follows ADR-0001: signed with `RS256`, issuer `dwms-auth-service`, audience `dwms-microservices`, valid for 15 minutes. The Location Reporting Service checks every token itself (Zero-Trust): signature, issuer, audience, expiry, and the claims `sub`, `role` and `tenant_id`.

### Roles and what each role can do

| Role | Submit a report | See reports | Update a report |
|---|---|---|---|
| `citizen` | Yes | Own district | Only the `description` of a report they submitted |
| `field_agent` | Yes | Own district | Every field |
| `supervisor` | Yes | Own district | Every field |
| `admin` | Yes | Every district | Every field |

A fifth value, `sensor`, only appears as the reporter role of reports sent by smart bins through the IoT endpoint. Users cannot get a `sensor` token.

### Getting a token for local development

Store the base URL and two tokens in variables: a field agent and a citizen of the same district.

```bash
BASE=http://localhost:8001
AGENT=$(python scripts/dev_token.py --role field_agent --tenant district-douala-01)
CITIZEN=$(python scripts/dev_token.py --role citizen --tenant district-douala-01 --sub citizen-ada)
```

| Option | Default | Use |
|---|---|---|
| `--role` | `citizen` | `citizen`, `field_agent`, `supervisor` or `admin` |
| `--tenant` | `district-douala-01` | The district written into the token |
| `--sub` | A new random id | The user id. Set it when several tokens must belong to the same person |
| `--minutes` | `15` | Lifetime, as in ADR-0001 |

Each token expires after 15 minutes. When a call answers `401` with `Token expired`, run the same command again. Do not paste tokens into issues, pull requests or screenshots.

## Step 4: Submit your first waste report (`POST /reports`)

A field agent reports a pile of household waste next to a market in Douala:

```bash
curl -i -X POST "$BASE/reports" \
  -H "Authorization: Bearer $AGENT" \
  -H "Content-Type: application/json" \
  -d '{
    "latitude": 4.0511,
    "longitude": 9.7679,
    "accuracy_m": 8,
    "location_source": "gps",
    "amount_bucket": "high",
    "waste_type": "household",
    "description": "Pile next to the market entrance, blocking the gutter"
  }'
```

### Required fields

| Field | Type | Rule |
|---|---|---|
| `latitude` | number | WGS 84 decimal degrees, from -90 to 90 |
| `longitude` | number | WGS 84 decimal degrees, from -180 to 180 |
| `amount_bucket` | string | `empty`, `low`, `moderate`, `high` or `overflow` |
| `waste_type` | string | `household`, `plastic`, `organic`, `construction`, `electronic`, `hazardous`, `mixed` or `other` |

Latitude and longitude are separate fields so that an app cannot swap their order by mistake. In Douala and Yaoundé, the latitude is the smaller number (Douala is about 4.05 N, 9.77 E).

### Optional fields

| Field | Type | Rule |
|---|---|---|
| `accuracy_m` | number | GPS accuracy radius in metres, from 0 to 10 000 |
| `location_source` | string | `gps` (default) or `manual_pin` when the user drops a pin because GPS is weak. `sensor` is refused |
| `description` | string | Free text, at most 500 characters |
| `observed_at` | date-time | When the waste was seen, in ISO 8601 UTC (for example `2026-11-17T07:45:00Z`). Defaults to the time the server receives the report, and cannot be in the future |

Do not send `id`, `status`, `reporter` or `tenant_id`. The server sets them, the reporter and district come from your token, and any field the API does not know is refused with `422`.

A citizen who saw waste while offline sends the report later, with a manual pin and the time of the sighting:

```bash
curl -s -X POST "$BASE/reports" \
  -H "Authorization: Bearer $CITIZEN" \
  -H "Content-Type: application/json" \
  -d '{"latitude": 4.0469, "longitude": 9.7042, "location_source": "manual_pin",
       "amount_bucket": "overflow", "waste_type": "mixed",
       "observed_at": "2026-11-17T07:45:00Z"}'
```

### Reading the response

A successful submission answers `201 Created`. The `Location` header gives the address of the new report:

```text
HTTP/1.1 201 Created
location: /reports/7f3c2a6e-1b4d-4f7a-9e2a-5c8d1e0b9a11
content-type: application/json
```

```json
{
  "id": "7f3c2a6e-1b4d-4f7a-9e2a-5c8d1e0b9a11",
  "tenant_id": "district-douala-01",
  "latitude": 4.0511,
  "longitude": 9.7679,
  "accuracy_m": 8.0,
  "location_source": "gps",
  "amount_bucket": "high",
  "waste_type": "household",
  "description": "Pile next to the market entrance, blocking the gutter",
  "status": "open",
  "reporter": {"id": "4b0e…", "role": "field_agent"},
  "observed_at": "2026-11-18T08:30:02Z",
  "created_at": "2026-11-18T08:30:02Z",
  "updated_at": "2026-11-18T08:30:02Z",
  "version": 1
}
```

- `status` always starts as `open`.
- `reporter` and `tenant_id` were taken from your token.
- `observed_at` equals the receive time because you did not send one; `created_at` is always the server's receive time.
- `version` starts at `1` and grows by one at each update.

Keep the id of your report for the next steps (use your own value):

```bash
REPORT_ID=7f3c2a6e-1b4d-4f7a-9e2a-5c8d1e0b9a11
```

## Step 5: List and filter reports (`GET /reports`)

```bash
curl -s "$BASE/reports" -H "Authorization: Bearer $AGENT"
```

```json
{"items": [{"id": "7f3c2a6e-…", "amount_bucket": "high", "status": "open", "…": "…"}], "next_cursor": null}
```

`items` holds full reports, newest first. You only see reports of your own district (an `admin` sees all of them).

### Filtering by area, amount, type and status

| Parameter | Example | Meaning |
|---|---|---|
| `bbox` | `4.02,9.68,4.08,9.78` | Only reports inside the box `lat_min,lon_min,lat_max,lon_max` |
| `amount_bucket` | `high,overflow` | One or more buckets, separated by commas |
| `waste_type` | `plastic,mixed` | One or more waste types |
| `status` | `open` | One or more statuses |
| `updated_since` | `2026-11-18T08:00:00Z` | Only reports created or changed after this instant |
| `limit` | `50` | Page size, from 1 to 500 (default 100) |

Different filters combine with AND; values inside one filter combine with OR. Open reports with a lot of waste around the market:

```bash
curl -s -G "$BASE/reports" -H "Authorization: Bearer $AGENT" \
  --data-urlencode "bbox=4.02,9.68,4.08,9.78" \
  --data-urlencode "amount_bucket=high,overflow" \
  --data-urlencode "status=open"
```

Watch the order of `bbox`: latitude comes first, unlike GeoJSON, which puts longitude first. A box with a minimum larger than its maximum is refused with `422`.

`updated_since` is useful for an app that syncs: remember when you last synced, and ask only for what changed since then.

### Reading the next page

When more reports match than `limit`, the answer contains a `next_cursor`. Send it back as `cursor`, with the same filters, to get the next page. `next_cursor: null` means you reached the last page.

```bash
curl -s "$BASE/reports?limit=2" -H "Authorization: Bearer $AGENT"
# copy the next_cursor value from the answer, then:
curl -s -G "$BASE/reports" -H "Authorization: Bearer $AGENT" \
  --data-urlencode "limit=2" --data-urlencode "cursor=<next_cursor value>"
```

Treat the cursor as opaque: do not build or change it. It marks the position of the last report you received (its creation time and id), so reports that arrive while you page do not shift the pages. With page numbers, a new report would push an item onto the next page and you would see it twice.

## Step 6: Read one report (`GET /reports/{report_id}`)

```bash
curl -i "$BASE/reports/$REPORT_ID" -H "Authorization: Bearer $AGENT"
```

```text
HTTP/1.1 200 OK
etag: "1"
content-type: application/json
```

The body is the same report object as in Step 4. The `ETag` header is the report's `version`, in double quotes. Keep it: you need it to update the report.

You get `404` if no report has this id in your district, and `422` if the id is not a valid UUID.

## Step 7: Update a report (`PATCH /reports/{report_id}`)

An update is partial: only the fields you send change. You can change `amount_bucket`, `waste_type`, `description` and `status`. The position and the reporter cannot change; if the waste moved, submit a new report.

The pile has grown. The field agent sends the `ETag` read in Step 6 in `If-Match`:

```bash
curl -i -X PATCH "$BASE/reports/$REPORT_ID" \
  -H "Authorization: Bearer $AGENT" \
  -H "Content-Type: application/json" \
  -H 'If-Match: "1"' \
  -d '{"amount_bucket": "overflow"}'
```

The answer is `200` with the updated report, `"version": 2` and a new header `etag: "2"`. Use the new value for your next update.

The quotes are part of the `ETag`. In Bash, put the whole header in single quotes, as above, so the double quotes are sent.

After the SPF (the waste-collection service provider) clears the site, a field agent closes the report:

```json
{"status": "collected", "amount_bucket": "empty"}
```

| Status | Meaning |
|---|---|
| `open` | The waste is there |
| `collection_requested` | An SPF collection request exists for this site |
| `collected` | The SPF cleared the site |
| `invalid` | Not waste, a duplicate or spam. The report is kept for audit instead of being deleted |

To clear a description, send `{"description": null}`. The other fields cannot be set to `null`.

### Who may change which fields

A `field_agent`, `supervisor` or `admin` may change every field of any report in their district. A `citizen` may only change the `description`, and only on a report they submitted (the token's `sub` must equal the report's `reporter.id`).

The citizen from Step 4 corrects the description of their own report (use the id and version returned to them):

```bash
curl -s -X PATCH "$BASE/reports/<citizen report id>" \
  -H "Authorization: Bearer $CITIZEN" \
  -H "Content-Type: application/json" \
  -H 'If-Match: "1"' \
  -d '{"description": "Behind the bus station, near the water point"}'
```

If the same citizen tries to set `"status": "collected"`, the answer is `403`:

```json
{"type": "https://dwms.example/problems/forbidden", "title": "Forbidden", "status": 403,
 "instance": "/reports/…", "detail": "Citizens can only change the description"}
```

### Avoiding lost updates with `ETag` and `If-Match`

Two field agents open the same report, both at version 2. Agent A marks it `collected`. A minute later, agent B, still looking at the old screen, sets the amount to `high`. Without a check, B's write would silently undo A's work.

`If-Match` prevents this. The database applies an update only if the report's version still equals the one you send (`UPDATE … WHERE id = … AND version = 2`). This is optimistic concurrency, a compare-and-swap: nobody holds a lock between reading and writing, which suits mobile apps that may lose their connection in between.

```mermaid
sequenceDiagram
    participant A as Field agent A
    participant S as locations service
    participant B as Field agent B
    A->>S: GET /reports/{id}
    S-->>A: 200, ETag "2"
    B->>S: GET /reports/{id}
    S-->>B: 200, ETag "2"
    A->>S: PATCH status=collected, If-Match "2"
    S-->>A: 200, ETag "3"
    B->>S: PATCH amount_bucket=high, If-Match "2"
    S-->>B: 412 Precondition Failed, ETag "3"
    B->>S: GET /reports/{id}
    S-->>B: 200, ETag "3" (status collected)
```

Agent B receives `412`, and nothing is overwritten:

```json
{"type": "https://dwms.example/problems/version-conflict",
 "title": "Report changed since you read it", "status": 412,
 "instance": "/reports/…", "detail": "Reload the report and retry with its new ETag."}
```

The right reaction is to read the report again, show the user what changed, and retry with the new `ETag` only if the change still makes sense. Sending a `PATCH` without `If-Match` answers `428 Precondition Required`.

## Step 8: Understand error responses (Problem Details)

Every error uses Problem Details (RFC 9457), with the media type `application/problem+json`:

| Field | Meaning |
|---|---|
| `type` | A URI that identifies the kind of problem, for example `…/validation-error` |
| `title` | A short, human-readable summary |
| `status` | The HTTP status code, repeated in the body |
| `detail` | An explanation of this occurrence |
| `instance` | The path of the request |
| `errors` | Validation errors only: one `{field, message}` per invalid field |

Send a report with an impossible latitude and an unknown amount bucket:

```bash
curl -s -X POST "$BASE/reports" \
  -H "Authorization: Bearer $AGENT" \
  -H "Content-Type: application/json" \
  -d '{"latitude": 95, "longitude": 9.7679, "amount_bucket": "huge", "waste_type": "household"}'
```

```json
{
  "type": "https://dwms.example/problems/validation-error",
  "title": "Validation error",
  "status": 422,
  "instance": "/reports",
  "detail": "One or more fields are invalid.",
  "errors": [
    {"field": "latitude", "message": "Input should be less than or equal to 90"},
    {"field": "amount_bucket", "message": "Input should be 'empty', 'low', 'moderate', 'high' or 'overflow'"}
  ]
}
```

In an app, use `status` and `errors[].field` to decide what to do (for example, highlight the latitude field). Do not compare the `message` text: its wording may change.

| Status | When | What the client should do |
|---|---|---|
| `401` | Token missing, invalid or expired | Get a new token, then retry |
| `403` | Your role may not make this change | Do not retry; hide the action for this role |
| `404` | No such report in your district | Do not retry; refresh the list |
| `412` | The report changed since you read it | Read it again, then decide whether to retry |
| `422` | A field is missing or invalid | Fix the fields listed in `errors` |
| `428` | `If-Match` is missing | Read the report, send its `ETag` |
| `503` | The token could not be checked because the Auth service is unreachable (on `/healthz`: the database is unreachable) | Wait (the `Retry-After` header gives the seconds), then retry |

## Why you may get a 404: district isolation

DWMS serves several districts from one service. Every report belongs to the district of the person who submitted it, and the district always comes from the token, never from the request. Users only see and change the reports of their own district; only an `admin` sees every district.

A report from another district answers `404`, not `403`. With `403`, a user could try ids and learn which ones exist in other districts; with `404`, another district's report is indistinguishable from a report that does not exist. Lists never include other districts' reports.

Try it with a token from another district:

```bash
YAOUNDE=$(python scripts/dev_token.py --role field_agent --tenant district-yaounde-01)
curl -s "$BASE/reports/$REPORT_ID" -H "Authorization: Bearer $YAOUNDE"
```

```json
{"type": "https://dwms.example/problems/not-found", "title": "Not found", "status": 404,
 "instance": "/reports/7f3c2a6e-…", "detail": "No report 7f3c2a6e-… in your district"}
```

If you get `404` for a report you just created, check that both tokens use the same `--tenant`.

## Retrying safely after a network failure

Mobile networks drop. When a request times out, you do not know whether the server received it, so the question is whether sending it again is safe.

| Call | Safe to retry? | Why |
|---|---|---|
| `GET /healthz`, `GET /reports`, `GET /reports/{id}` | Yes | Reading never changes anything |
| `PATCH /reports/{id}` with `If-Match` | Yes | If the first attempt went through, the version moved and the retry gets `412`. Read the report to confirm your change is there |
| `POST /reports` | Not yet | Each `POST` creates a new report, so a retry after a lost answer can create a duplicate |

Until Feature 20 adds the `Idempotency-Key` header, a client that retries a `POST` should:

1. Keep the original `observed_at`, so a duplicate at least carries the right time.
2. Before retrying, list the reports near the position (`bbox`, `updated_since`) to see whether the first attempt arrived.
3. Leave real duplicates to a field agent or supervisor, who can set them to `invalid`.

For `503`, wait the number of seconds given in `Retry-After`, then retry with growing delays (for example 1, 2, then 4 seconds) and a maximum number of attempts. A `503` from the Auth check does not mean your token is bad: do not log the user out.

## What happens next: from a report to the map

The service stores each report in PostGIS (table `locations.waste_reports`) as a point in WGS 84 (SRID 4326), with a GiST spatial index so that area queries stay fast. Other features then use these reports:

- The Map service (Feature 24) reads the reports inside the user's viewport and colours each marker by `amount_bucket`, using the palette of Feature 25.
- Feature 23 shows old reports as "unknown / stale" on the map. Staleness is computed from the report's age; it is not a value you can submit.
- When an SPF collection request exists for a site (Requests service, Feature 30), the report's status becomes `collection_requested`, then `collected` once the site is clean.
- Photos (Feature 19) and smart-bin readings (Feature 22) arrive through their own features, not through this API.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `curl: (7) Failed to connect to localhost port 8001` | The service is not running | Start it (Step 1) and keep its terminal open |
| `/healthz` answers `503`, `"database": "unreachable"` | PostGIS is stopped or `DATABASE_URL` is wrong | `docker start dwms-postgis`, check `DATABASE_URL`, restart the service |
| `401`, `Send Authorization: Bearer <access token>` | The header is missing or misspelled | Check `-H "Authorization: Bearer $AGENT"` and that the variable is set (`echo $AGENT`) |
| `401`, `Token expired` | Tokens live 15 minutes | Create a new token (Step 3) |
| `401`, `Invalid token: Signature verification failed` | The service trusts another public key, for example after `.dev-keys` was recreated | Export `AUTH_PUBLIC_KEY` again and restart the service |
| `401`, `Invalid token: …`, and your token variable contains `Created a dev key pair` | You captured the first run of the script | Run the token command again; the key pair already exists |
| `503`, `Token verification is not configured` | The service started without `AUTH_PUBLIC_KEY` or `AUTH_JWKS_URL` | Export `AUTH_PUBLIC_KEY` in the service terminal and restart it |
| `404` for a report you just created | The two tokens have different districts | Use the same `--tenant` |
| `403` for a citizen | Citizens may only change the description of their own reports | Use a field agent token, or only send `description` |
| `412` | Someone else, or your own earlier attempt, changed the report | `GET` the report, then retry with the new `ETag` |
| `428` | `If-Match` is missing | Add `-H 'If-Match: "<version>"'` |
| `422`, field `bbox` | Wrong order or format | Use `lat_min,lon_min,lat_max,lon_max` |
| `422`, `Extra inputs are not permitted` | The body contains a field the API sets itself | Remove `id`, `status`, `reporter` or `tenant_id` from the `POST` body |
| `export: command not found` or `$(...)` not working | You are in PowerShell or cmd | Use Git Bash on Windows |

## Reference

### OpenAPI contract

- [`docs/api/locations.yaml`](../api/locations.yaml): the full contract (OpenAPI 3.1, version 0.2.0) from 18/IMP, PR #95. It is the source of truth for fields, status codes and examples.
- [`services/locations/README.md`](../../services/locations/README.md): how the service works, configuration variables and checks.
- <http://localhost:8001/docs>: interactive documentation, while the service runs locally.

| Method and path | Token | Purpose |
|---|---|---|
| `GET /healthz` | No | Service and database check |
| `POST /reports` | Yes | Submit a report |
| `GET /reports` | Yes | List and filter reports, one page at a time |
| `GET /reports/{report_id}` | Yes | Read one report and its `ETag` |
| `PATCH /reports/{report_id}` | Yes, plus `If-Match` | Change amount, type, description or status |

### Related features and decisions

- [ADR-0001: JWT authentication](../architecture/adr/ADR-0001-jwt-authentication.md) (PR #17): token format, roles and districts.
- Feature 12, JWT login and refresh: issues the tokens used here.
- Feature 18, IoT endpoint (second implementer) and 18/TEST (`test/obj1/report-e2e`).
- Feature 19, photo attach; Feature 20, idempotency; Feature 21, PostGIS schema and seeding; Feature 22, MQTT ingestion; Feature 23, staleness TTL.
- Feature 24, viewport endpoint and cache; Feature 25, palette and marker style; Feature 30, SPF request creation.
- [README](../../README.md): Objective 1 (collect waste-location information) and the palette.
- [SUB_MODULES.md](../../SUB_MODULES.md): who builds which feature.
- [RFC 9457, Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
