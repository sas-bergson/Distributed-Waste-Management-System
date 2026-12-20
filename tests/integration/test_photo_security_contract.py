"""Feature 19 (Photo attach), TEST role: security/abuse + contract tests. Objective 1.

Scope: functional upload/list/delete tests belong to the other tester (Discussions #185, #219).
This file covers authentication attacks, district isolation, abuse cases and the OpenAPI contract.

Contract source: IMP's PR #350 (docs/api/photo-svc.yaml).

Local run (no Docker, no Feature 18): start photo-svc with STORAGE_BACKEND=memory and
AUTH_PUBLIC_KEY set to a test public key, then export:
    DWMS_TEST_PRIVATE_KEY   path to the matching test private key (PEM)
    DWMS_TEST_PUBLIC_KEY    path to the test public key (PEM), used for the key-confusion attack
    PHOTO_SVC_URL           default http://127.0.0.1:8005 (set to the gateway URL to test through it)
    DWMS_CREATE_REPORT_PATH report-creation endpoint of Feature 18; empty = use random report UUIDs
    DWMS_FEATURE18          set to 1 when photo-svc verifies reports against a real Feature 18
Keys and tokens never live in the repository.
"""
import base64
import hashlib
import hmac
import json
import os
import struct
import time
import zlib
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pytest
import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

BASE_URL = os.getenv("PHOTO_SVC_URL", "http://127.0.0.1:8005")
PRIVATE_KEY_FILE = os.getenv("DWMS_TEST_PRIVATE_KEY", "")
PUBLIC_KEY_FILE = os.getenv("DWMS_TEST_PUBLIC_KEY", "")
CREATE_REPORT_PATH = os.getenv("DWMS_CREATE_REPORT_PATH", "")  # ASSUMED (Feature 18); "" = random UUIDs
ISSUER = "dwms-auth-service"
AUDIENCE = "dwms-microservices"

PATHS = {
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

needs_f18 = pytest.mark.skipif(
    not os.getenv("DWMS_FEATURE18"),
    reason="needs Feature 18: with the default no-op verifier photo-svc accepts any report UUID",
)


# ------------------------------------------------------------------ helpers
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


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _valid_claims(sub="user-a", role="citizen", tenant="district-1") -> dict:
    now = int(time.time())
    return {"sub": sub, "role": role, "tenant_id": tenant, "iss": ISSUER, "aud": AUDIENCE,
            "iat": now, "exp": now + 600}


def _forge_none(claims: dict) -> str:
    """Unsigned token with alg 'none': a classic authentication bypass attempt."""
    return f"{_b64(json.dumps({'alg': 'none', 'typ': 'JWT'}).encode())}.{_b64(json.dumps(claims).encode())}."


def _forge_hs256(secret: bytes, claims: dict) -> str:
    """Key-confusion attack: HS256 token whose HMAC key is the server's public key."""
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps(claims).encode())
    sig = hmac.new(secret, f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64(sig)}"


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"} if token else {}


def upload(client, report_id, token, image=VALID_IMAGE, filename=None):
    name, content, mime = image
    return client.post(PATHS["upload"].format(report_id=report_id), headers=auth(token),
                       files={"file": (filename or name, content, mime)})


def list_photos(client, report_id, token="", **params):
    return client.get(PATHS["list"].format(report_id=report_id), headers=auth(token), params=params)


def delete_photo(client, photo_id, token=""):
    return client.delete(PATHS["delete"].format(photo_id=photo_id), headers=auth(token))


def _spec():
    if not SPEC_FILE.exists():
        pytest.skip("docs/api/photo-svc.yaml not available locally")
    return yaml.safe_load(SPEC_FILE.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ fixtures
@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=30) as c:
        yield c


@pytest.fixture(scope="session")
def private_pem():
    if not PRIVATE_KEY_FILE or not Path(PRIVATE_KEY_FILE).exists():
        pytest.skip("set DWMS_TEST_PRIVATE_KEY (the service must trust the matching public key)")
    return Path(PRIVATE_KEY_FILE).read_bytes()


@pytest.fixture(scope="session")
def public_pem():
    if not PUBLIC_KEY_FILE or not Path(PUBLIC_KEY_FILE).exists():
        pytest.skip("set DWMS_TEST_PUBLIC_KEY")
    return Path(PUBLIC_KEY_FILE).read_bytes()


@pytest.fixture(scope="session")
def mint(private_pem):
    def _mint(sub="user-a", role="citizen", tenant="district-1", **overrides):
        claims = _valid_claims(sub, role, tenant)
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}  # None removes a claim
        return jwt.encode(claims, private_pem, algorithm="RS256")

    return _mint


@pytest.fixture
def tok_a(mint):  # citizen A, district 1 (the uploader)
    return mint("user-a", "citizen", "district-1")


@pytest.fixture
def tok_a2(mint):  # another citizen, SAME district
    return mint("user-a2", "citizen", "district-1")


@pytest.fixture
def tok_sup(mint):  # supervisor of district 1
    return mint("sup-1", "supervisor", "district-1")


@pytest.fixture
def tok_b(mint):  # citizen of ANOTHER district
    return mint("user-b", "citizen", "district-2")


@pytest.fixture
def tok_admin(mint):  # admin (may inspect across districts)
    return mint("admin-1", "admin", "district-9")


@pytest.fixture
def report_a(client, tok_a):
    """A report for citizen A. Without Feature 18 any UUID works (no-op verifier)."""
    if not CREATE_REPORT_PATH:
        return str(uuid4())
    r = client.post(CREATE_REPORT_PATH, headers=auth(tok_a), json=REPORT_BODY)
    assert r.status_code == 201, f"cannot create report as A: {r.status_code} {r.text[:200]}"
    return r.json()["id"]


@pytest.fixture
def photo_a(client, report_a, tok_a):
    """A photo uploaded by citizen A (this also claims the report for district 1)."""
    r = upload(client, report_a, tok_a)
    assert r.status_code == 201, f"cannot upload as A: {r.status_code} {r.text[:200]}"
    return r.json()["photo_id"]


# ------------------------------------------------------------------ authentication
def test_unauthenticated_requests_get_401(client):
    assert list_photos(client, UNKNOWN_ID).status_code == 401
    assert delete_photo(client, UNKNOWN_ID).status_code == 401
    assert upload(client, UNKNOWN_ID, "").status_code == 401


def test_garbage_token_is_401_with_bearer_challenge(client):
    r = upload(client, UNKNOWN_ID, "not-a-jwt")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate", "").lower().startswith("bearer")


def test_forged_alg_none_admin_token_is_rejected(client):
    token = _forge_none(_valid_claims("attacker", "admin", "district-1"))
    assert list_photos(client, UNKNOWN_ID, token).status_code == 401


def test_hs256_key_confusion_token_is_rejected(client, public_pem):
    token = _forge_hs256(public_pem, _valid_claims("attacker", "admin", "district-1"))
    assert list_photos(client, UNKNOWN_ID, token).status_code == 401


def test_token_signed_by_a_different_key_is_rejected(client):
    rogue = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = rogue.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
    token = jwt.encode(_valid_claims("attacker", "admin", "district-1"), pem, algorithm="RS256")
    assert list_photos(client, UNKNOWN_ID, token).status_code == 401


_NOW = int(time.time())


@pytest.mark.parametrize("overrides", [
    {"exp": _NOW - 3600, "iat": _NOW - 7200},  # expired
    {"aud": "someone-else"},                    # wrong audience
    {"iss": "evil-issuer"},                     # wrong issuer
    {"tenant_id": None},                        # missing tenant
    {"role": "root"},                           # unknown role
    {"exp": None},                              # missing expiry
], ids=["expired", "wrong-audience", "wrong-issuer", "missing-tenant", "unknown-role", "missing-exp"])
def test_invalid_claims_are_rejected(client, mint, overrides):
    assert list_photos(client, UNKNOWN_ID, mint(**overrides)).status_code == 401


# ------------------------------------------------------------------ upload abuse
def test_spoofed_content_type_is_415(client, report_a, tok_a):
    """A non-image body labelled image/png must be refused: content is checked, not the header."""
    assert upload(client, report_a, tok_a, image=("photo.png", FAKE_EXE, "image/png")).status_code == 415


def test_empty_file_is_400(client, report_a, tok_a):
    assert upload(client, report_a, tok_a, image=("empty.png", b"", "image/png")).status_code == 400


def test_file_of_exactly_5mb_is_accepted(client, report_a, tok_a):
    data = PNG + b"\x00" * (MAX_BYTES - len(PNG))
    assert len(data) == MAX_BYTES
    assert upload(client, report_a, tok_a, image=("max.png", data, "image/png")).status_code == 201


def test_file_one_byte_over_5mb_is_413_problem_json(client, report_a, tok_a):
    data = PNG + b"\x00" * (MAX_BYTES - len(PNG) + 1)
    r = upload(client, report_a, tok_a, image=("big.png", data, "image/png"))
    assert r.status_code == 413
    assert r.headers.get("content-type", "").startswith("application/problem+json")
    assert "request_id" in r.json()


def test_path_traversal_filename_is_neutralised(client, report_a, tok_a):
    r = upload(client, report_a, tok_a, filename="../../etc/passwd.png")
    if r.status_code == 201:
        assert ".." not in r.text and "etc/passwd" not in r.text
    else:
        assert r.status_code in {400, 415, 422}


def test_double_extension_is_not_kept_executable(client, report_a, tok_a):
    r = upload(client, report_a, tok_a, filename="photo.png.php")
    if r.status_code == 201:
        assert ".php" not in r.text
    else:
        assert r.status_code in {400, 415, 422}


@pytest.mark.xfail(strict=False, reason="FINDING 5: only magic bytes are checked, so a JPEG header "
                                        "followed by HTML is accepted")
def test_jpeg_header_with_html_payload_is_rejected(client, report_a, tok_a):
    payload = b"\xff\xd8\xff\xe0" + b"<html><script>alert(1)</script></html>"
    assert upload(client, report_a, tok_a, image=("x.jpg", payload, "image/jpeg")).status_code == 415


@needs_f18
def test_upload_to_unknown_report_is_404(client, tok_a):
    assert upload(client, UNKNOWN_ID, tok_a).status_code == 404


def test_malformed_ids_are_422(client, tok_a):
    assert client.get("/v1/api/locations/not-a-uuid/photos", headers=auth(tok_a)).status_code == 422
    assert delete_photo(client, "not-a-uuid", tok_a).status_code == 422


@pytest.mark.parametrize("limit,expected", [(0, 422), (1, 200), (100, 200), (101, 422)])
def test_list_limit_bounds(client, report_a, tok_a, limit, expected):
    assert list_photos(client, report_a, tok_a, limit=limit).status_code == expected


# ------------------------------------------------------------------ response content
def test_upload_response_has_exactly_the_documented_fields(client, report_a, tok_a):
    r = upload(client, report_a, tok_a)
    assert r.status_code == 201
    body = r.json()
    assert set(body) == PHOTO_FIELDS, f"unexpected/missing fields: {set(body) ^ PHOTO_FIELDS}"
    assert body["mime_type"] == "image/png" and body["file_size"] == len(PNG)
    assert body["report_id"].lower() == str(report_a).lower()
    assert "tenants/" not in r.text, "internal S3 key leaked"


def test_list_does_not_leak_storage_keys(client, report_a, photo_a, tok_a):
    r = list_photos(client, report_a, tok_a)
    assert r.status_code == 200
    assert "object_key" not in r.text and "tenants/" not in r.text


def test_health_is_open_and_leaks_nothing(client):
    r = client.get(PATHS["health"])
    assert r.status_code in {200, 503}
    assert set(r.json()) == {"status", "storage"}
    assert not any(w in r.text.lower() for w in ("password", "secret", "access_key", "traceback"))


# ------------------------------------------------------------------ district isolation / authorization
def test_other_district_cannot_attach_to_a_claimed_report(client, report_a, photo_a, tok_b):
    assert upload(client, report_a, tok_b).status_code == 404


def test_other_district_cannot_list(client, report_a, photo_a, tok_b):
    assert list_photos(client, report_a, tok_b).status_code == 404


def test_other_district_cannot_delete_and_photo_survives(client, report_a, photo_a, tok_a, tok_b):
    assert delete_photo(client, photo_a, tok_b).status_code == 404
    still = list_photos(client, report_a, tok_a)
    assert still.status_code == 200
    assert any(p["photo_id"] == photo_a for p in still.json()["items"])


def test_same_district_other_citizen_cannot_delete(client, photo_a, tok_a2):
    assert delete_photo(client, photo_a, tok_a2).status_code == 403


def test_district_supervisor_can_delete(client, photo_a, tok_sup):
    assert delete_photo(client, photo_a, tok_sup).status_code == 204


def test_uploader_can_delete_own_photo_and_it_is_gone(client, report_a, photo_a, tok_a):
    assert delete_photo(client, photo_a, tok_a).status_code == 204
    items = list_photos(client, report_a, tok_a).json()["items"]
    assert all(p["photo_id"] != photo_a for p in items)
    assert delete_photo(client, photo_a, tok_a).status_code == 404  # second delete: already gone


def test_admin_can_list_across_districts(client, report_a, photo_a, tok_admin):
    r = list_photos(client, report_a, tok_admin)
    assert r.status_code == 200
    assert any(p["photo_id"] == photo_a for p in r.json()["items"])


# ------------------------------------------------------------------ contract
def test_spec_documents_401_on_every_photo_operation():
    spec = _spec()
    assert str(spec.get("openapi", "")).startswith("3."), "not an OpenAPI 3 document"
    photo_paths = {p: ops for p, ops in spec.get("paths", {}).items() if "photo" in p}
    assert photo_paths, "no photo paths declared"
    for path, ops in photo_paths.items():
        for method, op in ops.items():
            if method in HTTP_METHODS:
                codes = {str(code) for code in op.get("responses", {})}
                assert "401" in codes, f"{method.upper()} {path} does not document 401"


def test_spec_documents_expected_error_codes():
    spec = _spec()
    expected = {
        ("/v1/api/locations/{report_id}/photos", "post"): {"400", "401", "404", "413", "415"},
        ("/v1/api/locations/{report_id}/photos", "get"): {"401", "404"},
        ("/v1/api/photos/{photo_id}", "delete"): {"401", "403", "404"},
    }
    for (path, method), codes in expected.items():
        documented = {str(c) for c in spec["paths"][path][method]["responses"]}
        assert codes <= documented, f"{method.upper()} {path} is missing {codes - documented}"