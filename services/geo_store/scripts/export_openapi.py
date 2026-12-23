"""Export the Geo Store FastAPI OpenAPI 3.1 specification to docs/api/geo_store.openapi.json."""

import json
from pathlib import Path
import sys

# Ensure `app` is importable when invoked from repo root or services/geo_store/
SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from app.main import app  # noqa: E402


def export_openapi(output_path: Path | None = None) -> Path:
    target = output_path or (REPO_ROOT / "docs" / "api" / "geo_store.openapi.json")
    target.parent.mkdir(parents=True, exist_ok=True)

    schema = app.openapi()
    serialized = json.dumps(schema, indent=2, sort_keys=True) + "\n"
    target.write_text(serialized, encoding="utf-8")
    return target


if __name__ == "__main__":
    written_path = export_openapi()
    print(f"Exported OpenAPI spec to {written_path}")