import json
from pathlib import Path

from app.main import app

REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_PATH = REPO_ROOT / "docs" / "api" / "locations.openapi.json"


def test_openapi_spec_is_up_to_date() -> None:
    assert SPEC_PATH.exists(), f"Missing committed OpenAPI spec at {SPEC_PATH}"
    committed = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    generated = json.loads(json.dumps(app.openapi(), sort_keys=True))
    assert committed == generated, (
        "OpenAPI spec drift detected! Run `python services/locations/scripts/export_openapi.py`."
    )