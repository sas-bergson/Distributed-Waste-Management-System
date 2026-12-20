"""Feature 19 (Photo attach), TEST role: security/abuse + contract tests. Objective 1.

Scope: functional upload/list/delete tests belong to the other tester (Discussions #185, #219).
This file covers security cases and the OpenAPI contract.

Contract source: IMP's comments in PR #294 and PR #350 (docs/api/photo-svc.yaml).
Still ASSUMED: the Feature 18 report-creation endpoint and how to obtain tokens.

Environment variables (never hard-code secrets):
    DWMS_TOKEN_A    citizen A, district 1 (the uploader)
    DWMS_TOKEN_A2   a different citizen in the SAME district as A (optional)
    DWMS_TOKEN_B    a user in a DIFFERENT district
    DWMS_TOKEN_SUP  district supervisor of A's district (optional)
    GATEWAY_URL, DWMS_CREATE_REPORT_PATH (optional overrides)
"""
import base64
import json
import os
import struct
import zlib
from pathlib import Path

import httpx
import pytest
import yaml

BASE_URL = os.getenv("GATEWAY_URL", "http://localhost:8080")
TOKEN_A = os.getenv("DWMS_TOKEN_A", "")
TOKEN_A2 = os.getenv("DWMS_TOKEN_A2", "")
TOKEN_B = os.getenv("DWMS_TOKEN_B", "")
TOKEN_SUP = os.getenv("DWMS_TOKEN_SUP", "")

PATHS = {
    "create_report": os.getenv("DWMS_CREATE_REPORT_PATH", "/v1/api/locations"),  # ASSUMED
    "upload": "/v1/api/locations/{report_id}/photos",
    "list": "/v1/api/locations/{report_id}/photos",
    "delete": "/v1/api/photos/{photo_id}",
    "health": "/healthz",
}
REPORT_BODY = {"lat": 3.848, "lon": 11.502, "amount_bucket": "low", "waste_type": "household"}  # ASSUMED
PHOTO_FIELDS = {"photo_id", "report_id", "mime_type", "file_size", "uploaded_at"}
UNKNOWN_ID = "00000000-0000-0000-0000-000000000000"
MAX_BYTES = 5 * 1024 * 1024  # 5,242,880 bytes, confirmed by the IMP
SPEC_FILE = Path(__file__).resolve().parents[2] / "docs" / "api" / "photo-svc.yaml"
HTTP_METHODS = {"get", "put", "post", "delete", "patch"}

needs_b = pytest.mark.skipif(not TOKEN_B, reason="set DWMS_TOKEN_B (user in another district)")
needs_a2 = pytest.mark.skipif(not TOKEN_A2, reason="set DWMS_TOKEN_A2 (same district, other user)")
needs_sup = pytest.mark.skipif(not TOKEN_SUP, reason="set DWMS_TOKEN_SUP (district supervisor)")


def _tiny_png() -> bytes:
    """A real, valid 1x1 PNG built by hand (no extra dependency)."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixel = b"\x00\xff\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(pixel)) + chunk(b"IEND", b"")


PNG = _tiny_png()
VALID_IMAGE = ("bin.png", PNG, "image/png")
FAKE_EXE = b"MZ\x90\x00" + b"\x00" * 64  # Windows executable header, not an image


def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


# A forged JWT that claims admin and uses alg "none": a classic authentication bypass attempt.
FORGED_NONE_JWT = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': 'attacker', 'role': 'admin'})}."


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"} if token else {}


def upload(client, report_id, token, image=VALID_IMAGE, filename=None):
    name, content, mime = image
    return client.post(
        PATHS["upload"].format(report_id=report_id),
        headers=auth(token),
        files={"file": (filename or name, content, mime)},
    )


def list_photos(client, report_id, token=""):
    return client.get(PATHS["list"].format(report_id=report_id), headers=auth(token))


def delete_photo(client, photo_id, token=""):
    return client.delete(PATHS["delete"].format(photo_id=photo_id), headers=auth(token))


@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=10) as c:
        yield c


@pytest.fixture
def report_a(client):
    """A report owned by citizen A (needs Features 12 and 18)."""
    r = client.post(PATHS["create_report"], headers=auth(TOKEN_A), json=REPORT_BODY)
    assert r.status_code == 201, f"cannot create report as A: {r.status_code} {r.text[:200]}"
    return r.json()["id"]


@pytest.fixture
def photo_a(client, report_a):
    """A photo uploaded by citizen A."""
    r = upload(client, report_a, TOKEN_A)
    assert r.status_code == 201, f"cannot upload as A: {r.status_code} {r.text[:200]}"
    return r.json()["photo_id"]


# ------------------------------------------------------- authentication
def test_forged_alg_none_token_is_rejected(client):
    r = list_photos(client, UNKNOWN_ID, FORGED_NONE_JWT)
    assert r.status_code == 401


def test_garbage_token_is_rejected(client):
    r = upload(client, UNKNOWN_ID, "not-a-jwt")
    assert r.status_code == 401


def test_unauthenticated_cannot_list_photos(client):
    assert list_photos(client, UNKNOWN_ID).status_code == 401


def test_unauthenticated_cannot_delete_photo(client):
    assert delete_photo(client, UNKNOWN_ID).status_code == 401


def test_health_is_open_and_leaks_nothing(client):
    r = client.get(PATHS["health"])
    assert r.status_code in {200, 503}
    text = r.text.lower()
    assert not any(word in text for word in ("password", "secret", "access_key", "traceback"))


# ------------------------------------------------------- upload abuse
def test_spoofed_content_type_is_415(client, report_a):
    """A non-image body labelled image/png must be refused: content is checked, not the header."""
    r = upload(client, report_a, TOKEN_A, image=("photo.png", FAKE_EXE, "image/png"))
    assert r.status_code == 415


def test_empty_file_is_400(client, report_a):
    r = upload(client, report_a, TOKEN_A, image=("empty.png", b"", "image/png"))
    assert r.status_code == 400


def test_oversized_file_is_413_with_problem_json(client, report_a):
    big = (  "big.png", PNG + b"0" * MAX_BYTES, "image/png")  # valid header, over 5 MB
    r = upload(client, report_a, TOKEN_A, image=big)
    assert r.status_code == 413
    assert r.headers.get("content-type", "").startswith("application/problem+json")
    assert "request_id" in r.json()


def test_path_traversal_filename_is_neutralised(client, report_a):
    r = upload(client, report_a, TOKEN_A, filename="../../etc/passwd.png")
    if r.status_code == 201:
        assert ".." not in r.text and "etc/passwd" not in r.text
    else:
        assert r.status_code in {400, 415, 422}


def test_double_extension_is_not_kept_executable(client, report_a):
    r = upload(client, report_a, TOKEN_A, filename="photo.png.php")
    if r.status_code == 201:
        assert ".php" not in r.text
    else:
        assert r.status_code in {400, 415, 422}


def test_upload_to_unknown_report_is_404(client):
    assert upload(client, UNKNOWN_ID, TOKEN_A).status_code == 404


# ------------------------------------------------------- response content
def test_valid_upload_returns_documented_fields_and_no_storage_keys(client, report_a):
    r = upload(client, report_a, TOKEN_A)
    assert r.status_code == 201
    body = r.json()
    assert PHOTO_FIELDS <= set(body), f"missing fields: {PHOTO_FIELDS - set(body)}"
    assert "object_key" not in body and "tenants/" not in r.text, "internal S3 key leaked"


def test_list_does_not_leak_storage_keys(client, report_a, photo_a):
    r = list_photos(client, report_a, TOKEN_A)
    assert r.status_code == 200
    assert "object_key" not in r.text and "tenants/" not in r.text


# ------------------------------------------------------- district isolation / authorization
@needs_b
def test_other_district_cannot_attach(client, report_a):
    assert upload(client, report_a, TOKEN_B).status_code == 404


@needs_b
def test_other_district_cannot_list(client, report_a, photo_a):
    assert list_photos(client, report_a, TOKEN_B).status_code == 404


@needs_b
def test_other_district_cannot_delete_and_photo_survives(client, report_a, photo_a):
    assert delete_photo(client, photo_a, TOKEN_B).status_code == 404
    still = list_photos(client, report_a, TOKEN_A)
    assert still.status_code == 200
    assert any(p["photo_id"] == photo_a for p in still.json()["items"])


@needs_a2
def test_same_district_other_citizen_cannot_delete(client, photo_a):
    assert delete_photo(client, photo_a, TOKEN_A2).status_code == 403


@needs_sup
def test_district_supervisor_can_delete(client, photo_a):
    assert delete_photo(client, photo_a, TOKEN_SUP).status_code == 204


def test_uploader_can_delete_own_photo(client, photo_a):
    assert delete_photo(client, photo_a, TOKEN_A).status_code == 204


# ------------------------------------------------------- contract
@pytest.mark.skipif(not SPEC_FILE.exists(), reason="docs/api/photo-svc.yaml not available locally")
def test_spec_documents_401_on_every_photo_operation():
    spec = yaml.safe_load(SPEC_FILE.read_text(encoding="utf-8"))
    assert str(spec.get("openapi", "")).startswith("3."), "not an OpenAPI 3 document"
    photo_paths = {p: ops for p, ops in spec.get("paths", {}).items() if "photo" in p}
    assert photo_paths, "no photo paths declared"
    for path, ops in photo_paths.items():
        for method, op in ops.items():
            if method in HTTP_METHODS:
                codes = {str(code) for code in op.get("responses", {})}
                assert "401" in codes, f"{method.upper()} {path} does not document 401"