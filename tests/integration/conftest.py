"""Shared fixtures for Feature 19 (Photo attach) e2e tests.

Everything that depends on the real API contract is configurable through env
vars, so once the IMP's OpenAPI spec lands you only change defaults here.
"""
import os
import struct
import uuid
import zlib

import httpx
import pytest

BASE_URL = os.getenv("DWMS_BASE_URL", "http://localhost:8000")

# Endpoints (adjust to match the OpenAPI spec)
LOGIN_PATH = os.getenv("DWMS_LOGIN_PATH", "/auth/login")
REPORTS_PATH = os.getenv("DWMS_REPORTS_PATH", "/reports")
PHOTOS_PATH = os.getenv("DWMS_PHOTOS_PATH", "/reports/{report_id}/photos")

# Test accounts (seed them in the compose stack / fixtures)
USER_A = (os.getenv("DWMS_USER_A_EMAIL", "a@tenant-a.test"),
          os.getenv("DWMS_USER_A_PASSWORD", "password-a"))
USER_A2 = (os.getenv("DWMS_USER_A2_EMAIL", "a2@tenant-a.test"),
           os.getenv("DWMS_USER_A2_PASSWORD", "password-a2"))   # same tenant, different user
USER_B = (os.getenv("DWMS_USER_B_EMAIL", "b@tenant-b.test"),
          os.getenv("DWMS_USER_B_PASSWORD", "password-b"))     # different tenant

MAX_PHOTO_MB = int(os.getenv("DWMS_MAX_PHOTO_MB", "5"))


# ---------- image helpers ----------
def make_jpeg(size_bytes: int = 2048) -> bytes:
    """Minimal bytes with valid JPEG SOI/EOI markers, padded to size."""
    body = b"\x00" * max(size_bytes - 6, 0)
    return b"\xff\xd8\xff\xe0" + body + b"\xff\xd9"


def make_png() -> bytes:
    """A real 1x1 PNG."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    return sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


# ---------- http helpers ----------
@pytest.fixture(scope="session")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as c:
        yield c


def _login(client: httpx.Client, creds) -> dict:
    email, password = creds
    r = client.post(LOGIN_PATH, json={"email": email, "password": password})
    assert r.status_code == 200, f"login failed for {email}: {r.status_code} {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def headers_a(client):
    return _login(client, USER_A)


@pytest.fixture(scope="session")
def headers_a2(client):
    return _login(client, USER_A2)


@pytest.fixture(scope="session")
def headers_b(client):
    return _login(client, USER_B)


def _create_report(client, headers) -> str:
    r = client.post(
        REPORTS_PATH,
        headers=headers,
        json={"lat": 3.848, "lng": 11.502, "volume": "medium",
              "description": f"e2e photo test {uuid.uuid4()}"},
    )
    assert r.status_code in (200, 201), f"report create failed: {r.status_code} {r.text}"
    return r.json()["id"]


@pytest.fixture
def report_id(client, headers_a):
    return _create_report(client, headers_a)


@pytest.fixture
def photos_url():
    return lambda rid: PHOTOS_PATH.format(report_id=rid)


@pytest.fixture
def upload(client, photos_url):
    """upload(report_id, headers, content, filename, content_type) -> Response"""
    def _upload(rid, headers, content, filename="waste.jpg", content_type="image/jpeg"):
        return client.post(
            photos_url(rid),
            headers=headers,
            files={"file": (filename, content, content_type)},
        )
    return _upload
