# Waste report API: contract tests (Feature 18, TEST)

**Role:** 18/TEST, Group 4 (Locations), Objective 1 · **Author:** Joy Atehbih Chebegwen (@joychebs) · **Code:** [`tests/integration/`](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/205) · **Implementation under test:** [PR #95](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/95) (18/IMP)

## What these tests check

24 black-box tests call a running Location Reporting Service over HTTP, the way a real client (the reporter app, the map, the dashboard) would. They are written from the API contract [`docs/api/locations.yaml`](https://github.com/fanyicharllson/Distributed-Waste-Management-System/blob/feat/obj1/fanyi_charllson/report-api-user/docs/api/locations.yaml) and the Feature 18 design document, not from the code, so they catch any place where the service and its contract disagree.

| Group | What is checked | Expected answer |
|---|---|---|
| Health | `GET /healthz` works without a token | `200` |
| Valid reports | a report is created, read back, found in its map area (`bbox`), and keeps `observed_at` for offline submissions | `201` with `Location` and `ETag "1"`, then `200` |
| Invalid reports | missing fields, bad latitude/longitude, unknown waste type or amount, bad or future timestamp, malformed JSON, a reporter chosen in the body | `422`, naming the wrong field |
| Security | no token or a fake token; another district's report; a citizen changing the status | `401`, `404`, `403` |
| Updates | current version; an old version (no lost update); no `If-Match` | `200` (version 2), `412`, `428` |
| Re-check | a field agent moves `observed_at` forward; a time in the future or earlier than the current one | `200`, `422` |

## How to run them

The tests need a running service (see [PR #95](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/95), `services/locations/README.md`) started with a development public key, and the matching private key to sign test tokens (ADR-0001 claims: RS256, `iss`, `aud`, `sub`, `role`, `tenant_id`).

```bash
pip install -r tests/integration/requirements.txt
BASE_URL=http://127.0.0.1:8001 \
DEV_PRIVATE_KEY=services/locations/.dev-keys/private.pem \
python -m pytest -rA tests/integration
```

- Without `BASE_URL`, every test is reported as **skipped**, so the suite never fails on a machine with no service.
- Each run uses a **new random district**, so earlier data never changes the result and runs don't affect each other.

## Result

Run on 17 December 2026 against the service from #95, connected to a PostGIS database in the cloud: **24 passed**.

![Feature 18 contract tests: 24 passed](../assets/feature18-contract-tests.png)

## Design document coverage

| Design document (Feature 18, §17 testing) | Tests |
|---|---|
| Valid citizen / field-agent report | `test_valid_report_is_created`, `test_created_report_can_be_read_back` |
| Missing fields, invalid coordinates, unsupported type, malformed JSON | `test_missing_required_fields_are_listed`, `test_invalid_values_are_rejected`, `test_malformed_json_is_rejected` |
| Unauthenticated request rejected; operation outside the user's role | `test_request_without_token_is_401`, `test_request_with_a_fake_token_is_401`, `test_citizen_cannot_change_the_status` |
| Unknown or hidden report | `test_other_district_cannot_see_the_report` |
| Filters and paging | `test_created_report_appears_in_its_map_area` |
| Reliability: no lost update | `test_update_with_an_old_version_is_refused`, `test_update_without_if_match_is_428` |

## Not covered yet

- The **IoT/device endpoint** (second Feature 18 implementer): tests follow once its contract is published.
- **Retries with `Idempotency-Key`**: Feature 20.
- **Rate limiting**: not in the contract yet.
