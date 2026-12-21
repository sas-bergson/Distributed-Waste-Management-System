"""Feature 19 (Photo attach) - TEST role - branch: test/obj1/photo-e2e

These tests are written BEFORE the implementation, so they are expected to
FAIL until feat/obj1/photo is merged. Do not mark them xfail.
Depends on: Feature 18 (Waste report API).
"""
import uuid

import pytest

from .conftest import MAX_PHOTO_MB, make_jpeg, make_png

pytestmark = pytest.mark.e2e


# ===================== happy path =====================
class TestAttachHappyPath:
    def test_attach_jpeg(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, make_jpeg())
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["id"]
        assert body["photo_url"]
        assert body["report_id"] == report_id

    def test_attach_png(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, make_png(), "waste.png", "image/png")
        assert r.status_code == 201, r.text
        assert r.json()["photo_url"]

    def test_attach_multiple_photos(self, upload, report_id, headers_a):
        ids = set()
        for i in range(3):
            r = upload(report_id, headers_a, make_jpeg(1024 + i), f"p{i}.jpg")
            assert r.status_code == 201, r.text
            ids.add(r.json()["id"])
        assert len(ids) == 3

    def test_photo_listed_on_report(self, client, upload, report_id, headers_a, photos_url):
        up = upload(report_id, headers_a, make_jpeg())
        assert up.status_code == 201, up.text
        r = client.get(photos_url(report_id), headers=headers_a)
        assert r.status_code == 200, r.text
        photos = r.json()
        photos = photos["items"] if isinstance(photos, dict) else photos
        assert up.json()["id"] in [p["id"] for p in photos]

    def test_photo_url_is_fetchable(self, client, upload, report_id, headers_a):
        r = upload(report_id, headers_a, make_png(), "waste.png", "image/png")
        assert r.status_code == 201, r.text
        img = client.get(r.json()["photo_url"], headers=headers_a, follow_redirects=True)
        assert img.status_code == 200
        assert img.headers["content-type"].startswith("image/")

    def test_reporter_in_same_tenant_can_attach(self, upload, report_id, headers_a2):
        # same tenant, different user: allowed per RBAC (adjust if spec says owner-only)
        r = upload(report_id, headers_a2, make_jpeg())
        assert r.status_code in (201, 403), r.text


# ===================== validation =====================
class TestAttachValidation:
    def test_reject_text_file(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, b"hello world", "x.txt", "text/plain")
        assert r.status_code == 415, r.text

    def test_reject_pdf(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, b"%PDF-1.4 fake", "x.pdf", "application/pdf")
        assert r.status_code == 415, r.text

    def test_reject_spoofed_content_type(self, upload, report_id, headers_a):
        """Text bytes labelled image/jpeg must be rejected (magic-byte check)."""
        r = upload(report_id, headers_a, b"this is not an image", "fake.jpg", "image/jpeg")
        assert r.status_code in (415, 422), r.text

    def test_reject_executable_with_image_extension(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, b"MZ\x90\x00" + b"\x00" * 100, "evil.jpg", "image/jpeg")
        assert r.status_code in (415, 422), r.text

    def test_reject_empty_file(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, b"", "empty.jpg", "image/jpeg")
        assert r.status_code in (400, 422), r.text

    def test_reject_oversized_file(self, upload, report_id, headers_a):
        big = make_jpeg((MAX_PHOTO_MB * 1024 * 1024) + 1024)
        r = upload(report_id, headers_a, big, "big.jpg", "image/jpeg")
        assert r.status_code == 413, r.text

    def test_accept_file_at_size_limit(self, upload, report_id, headers_a):
        ok = make_jpeg((MAX_PHOTO_MB * 1024 * 1024) - 1024)
        r = upload(report_id, headers_a, ok, "limit.jpg", "image/jpeg")
        assert r.status_code == 201, r.text

    def test_missing_file_field(self, client, report_id, headers_a, photos_url):
        r = client.post(photos_url(report_id), headers=headers_a, data={"note": "no file"})
        assert r.status_code == 422, r.text

    def test_filename_path_traversal_is_sanitised(self, upload, report_id, headers_a):
        r = upload(report_id, headers_a, make_jpeg(), "../../etc/passwd.jpg", "image/jpeg")
        assert r.status_code in (201, 400, 422), r.text
        if r.status_code == 201:
            assert ".." not in r.json()["photo_url"]


# ===================== authn / authz =====================
class TestAttachAuth:
    def test_no_token(self, upload, report_id):
        r = upload(report_id, {}, make_jpeg())
        assert r.status_code == 401, r.text

    def test_invalid_token(self, upload, report_id):
        r = upload(report_id, {"Authorization": "Bearer not.a.jwt"}, make_jpeg())
        assert r.status_code == 401, r.text

    def test_report_not_found(self, upload, headers_a):
        r = upload(str(uuid.uuid4()), headers_a, make_jpeg())
        assert r.status_code == 404, r.text

    def test_malformed_report_id(self, upload, headers_a):
        r = upload("not-a-uuid", headers_a, make_jpeg())
        assert r.status_code in (404, 422), r.text

    def test_cross_tenant_attach_forbidden(self, upload, report_id, headers_b):
        """Tenant B must not attach photos to tenant A's report (see Feature 17)."""
        r = upload(report_id, headers_b, make_jpeg())
        assert r.status_code in (403, 404), r.text

    def test_cross_tenant_cannot_list_photos(self, client, upload, report_id,
                                             headers_a, headers_b, photos_url):
        assert upload(report_id, headers_a, make_jpeg()).status_code == 201
        r = client.get(photos_url(report_id), headers=headers_b)
        assert r.status_code in (403, 404), r.text
