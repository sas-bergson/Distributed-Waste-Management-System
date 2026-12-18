# Feature 18 contract tests (18/TEST)

Black-box tests for the Waste report API: they call a running Location Reporting Service over
HTTP, like a real client. Written from the contract `docs/api/locations.yaml` (#95) and the
scenarios in the Feature 18 design document §12.

| Group | What is checked |
|---|---|
| Positive (§12.1) | a valid report is created (`201`, `Location`, `ETag "1"`, reporter from the token), read back, found in its map area, keeps `observed_at` |
| Negative (§12.2) | missing fields, bad coordinates, unknown waste type or amount, bad or future timestamp, malformed JSON, reporter in the body → `422` with the field named |
| Security | no token or a fake token → `401`; another district → `404`; a citizen changing the status → `403` |
| Updates | current version → `200` and version 2; old version → `412` with no lost update; no `If-Match` → `428` |
| Re-check | a field agent moves `observed_at` forward → `200`; a time in the future or earlier than the current one → `422` |

## Run

```bash
pip install -r tests/integration/requirements.txt

# in services/locations (PR #95): create a dev key pair, then start the service trusting it
python scripts/dev_token.py
AUTH_PUBLIC_KEY="$(cat .dev-keys/public.pem)" uvicorn app.main:app --port 8001

# from the repository root
BASE_URL=http://localhost:8001 DEV_PRIVATE_KEY=services/locations/.dev-keys/private.pem python -m pytest -q tests/integration
```

Without `BASE_URL` the tests are skipped. Each run uses a new district (`e2e-…`), so earlier
runs never affect the results.
