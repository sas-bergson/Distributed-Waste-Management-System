"""Feature 19 (Photo attach), TEST role: security/abuse + contract tests. Objective 1.

Scope: functional upload/list/delete tests belong to the other tester (see
Discussions #185 and #219). This file covers security cases and the OpenAPI contract.

STATUS: written BEFORE the implementation exists, so these tests are EXPECTED
TO FAIL. Paths, status codes and response fields are ASSUMPTIONS. When the IMP
publishes docs/api/photo-svc.yaml, update the PATHS table below.

Secrets: tokens come from environment variables, never from this file.
    DWMS_TOKEN_A  - bearer token of user A (tenant 1)
    DWMS_TOKEN_B  - bearer token of user B (a DIFFERENT tenant)
"""
import os
import struct
import zlib
from pathlib import Path

import httpx
import pytest
import yaml

BASE_URL = os.getenv("GATEWAY_URL", "http://localhost:8080")  # API_BASE_URL in .env.example
TOKEN_A = os.getenv("DWMS_TOKEN_A", "")
TOKEN_B = os.getenv("DWMS_TOKEN_B", "")

# ASSUMED endpoints: align with docs/api/photo-svc.yaml once it exists.
PATHS = {
    "create_report": "/reports",
    "upload": "/reports/{report_id}/photos",
    "get": "/reports/{report_id}/photos/{photo_id}",
}
# ASSUMED report schema: align with the Feature 18 spec.
REPORT_BODY = {"lat": 3.848, "lon": 11.502, "amount_bucket": "low", "waste_type": "household"}

REJECTED = {400, 413, 415, 422}
HIDDEN = {403, 404}  # 404 is fine: it avoids revealing that the resource exists
SPEC_FILE = Path(__file__).resolve().parents[2] / "docs" / "api" / "photo-svc.yaml"
HTTP_METHODS = {"get", "put", "post", "delete", "patch"}


def _tiny_png() -> bytes:
    """A real, valid 1x1 PNG built by hand (no extra dependency)."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        crc = struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        return struct.pack(">I", len(data)) + body + crc

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixel = b"\x00\xff\x00\x00"  # filter byte + one red RGB pixel
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(pixel))
        + chunk(b"IEND", b"")
    )


VALID_IMAGE = ("bin.png", _tiny_png(), "image/png")
FAKE_EXE = b"MZ\x90\x00" + b"\x00" * 64  # Windows executable header, not an image


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"} if token else {}


def upload(client, report_id, token, image=VALID_IMAGE, filename=None):
    name, content, mime = image
    return client.post(
        PATHS["upload"].format(report_id=report_id),
        headers=auth(token),
        files={"file": (filename or name, content, mime)},
    )


@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=10) as c:
        yield c


@pytest.fixture
def report_a(client):
    """A report owned by user A (needs Features 12 and 18)."""
    r = client.post(PATHS["create_report"], headers=auth(TOKEN_A), json=REPORT_BODY)
    assert r.status_code == 201, f"cannot create report as user A: {r.status_code} {r.text[:200]}"
    return r.json()["id"]


# ---------------------------------------------------------------- security / abuse
def test_spoofed_content_type_is_rejected(client, report_a):
    """A non-image body labelled image/png must be refused: content is checked, not the header."""
    r = upload(client, report_a, TOKEN_A, image=("photo.png", FAKE_EXE, "image/png"))
    assert r.status_code in REJECTED


def test_path_traversal_filename_is_neutralised(client, report_a):
    r = upload(client, report_a, TOKEN_A, filename="../../etc/passwd.png")
    if r.status_code == 201:
        assert ".." not in r.text and "etc/passwd" not in r.text
    else:
        assert r.status_code in REJECTED


def test_double_extension_is_not_kept_executable(client, report_a):
    r = upload(client, report_a, TOKEN_A, filename="photo.png.php")
    if r.status_code == 201:
        assert ".php" not in r.text
    else:
        assert r.status_code in REJECTED


def test_other_tenant_cannot_attach_to_my_report(client, report_a):
    r = upload(client, report_a, TOKEN_B)
    assert r.status_code in HIDDEN


def test_other_tenant_cannot_read_my_photo(client, report_a):
    ok = upload(client, report_a, TOKEN_A)
    assert ok.status_code == 201
    photo_id = ok.json()["id"]
    r = client.get(
        PATHS["get"].format(report_id=report_a, photo_id=photo_id), headers=auth(TOKEN_B)
    )
    assert r.status_code in HIDDEN


def test_unauthenticated_cannot_read_photo(client, report_a):
    ok = upload(client, report_a, TOKEN_A)
    assert ok.status_code == 201
    photo_id = ok.json()["id"]
    r = client.get(PATHS["get"].format(report_id=report_a, photo_id=photo_id))
    assert r.status_code == 401


# ---------------------------------------------------------------- contract
@pytest.mark.skipif(not SPEC_FILE.exists(), reason="docs/api/photo-svc.yaml not published yet")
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