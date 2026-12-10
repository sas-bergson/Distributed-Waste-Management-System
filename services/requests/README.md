# SPF Request Service (`services/requests`)

Objective 3, Group 6. Owns SPF collection requests and their lifecycle.

- **Contract:** [`docs/api/requests.yaml`](../../docs/api/requests.yaml) (OpenAPI 3.1)
- **Design:** ADR-0004, SPF request creation and CAS transitions (proposed in PR #167)
- **Auth:** ADR-0001, the service verifies the Bearer JWT itself; `tenant_id` comes only from the token

## Status (Feature 30, 30/IMP)

| Part | State |
|------|-------|
| OpenAPI spec for create / read / health | done |
| Transition table (`app/transitions.py`) | done |
| CAS helper: conditional UPDATE, ETag / If-Match, CAS-miss mapping (`app/cas.py`) | done |
| Schema + Alembic migration (partial unique index for one active request per location) | next |
| FastAPI endpoints, JWT verification, idempotency-key store | next |
| Dockerfile, `/healthz`, Compose service block | next |

## Run the checks

```bash
cd services/requests
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
ruff check . && ruff format --check .
mypy app tests
```
