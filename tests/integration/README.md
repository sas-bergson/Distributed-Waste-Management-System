# Feature 19 - Photo attach - TEST (`test/obj1/photo-e2e`)

## Setup
```bash
pip install -r requirements-test.txt
docker compose up -d          # gateway on :8000 by default
pytest -m e2e -v
```

## Config (env vars)
| Var | Default |
|---|---|
| DWMS_BASE_URL | http://localhost:8000 |
| DWMS_LOGIN_PATH | /auth/login |
| DWMS_REPORTS_PATH | /reports |
| DWMS_PHOTOS_PATH | /reports/{report_id}/photos |
| DWMS_MAX_PHOTO_MB | 5 |
| DWMS_USER_A/A2/B_EMAIL, _PASSWORD | seeded test users (A, A2 = tenant A; B = tenant B) |

Align paths, limits and status codes with the OpenAPI spec once `feat/obj1/photo` pushes it.
These tests fail until the feature is implemented. That is intended (definition of the first TEST deliverable).
