"""Idempotency-Key helpers for POST /reports (Feature 20). Storage lives in the repository.

Contract (docs/locations/reference/idempotency.md):
- A key is scoped to (district, reporter, key): one user can never collide with, replay, or even
  detect another user's keys.
- The same key + the same request replays the original report; no second report is created.
- The same key + a different request is refused (422), never silently served the old answer.
"""

import hashlib
import hmac
import json
import re

from fastapi import Request

from app.problems import ProblemError
from app.schemas import ReportCreate

HEADER = "Idempotency-Key"
REPLAYED_HEADER = "Idempotency-Replayed"
# Printable ASCII, no spaces: safe in logs, URLs and SQL parameters alike
_KEY = re.compile(r"[\x21-\x7e]{1,128}")
_FINGERPRINT_VERSION = "v1"


class IdempotencyKeyReuse(Exception):
    """The key was already used for a different request."""


class IdempotencyInProgress(Exception):
    """The first request with this key is still running; retry shortly."""


def read_key(request: Request, *, required: bool) -> str | None:
    """The validated header value, or None when the client sent no key."""
    values = request.headers.getlist(HEADER)
    if not values:
        if required:
            raise ProblemError(
                428,
                "idempotency-key-required",
                "Idempotency-Key required",
                f"Send an {HEADER} header (a UUID is fine) so this request can be retried safely.",
            )
        return None
    if len(values) > 1:
        raise _bad_key("Send the header once.")
    key = values[0].strip()
    if not _KEY.fullmatch(key):
        raise _bad_key("Use 1 to 128 printable ASCII characters, no spaces (a UUID is fine).")
    return key


def _bad_key(detail: str) -> ProblemError:
    return ProblemError(400, "invalid-idempotency-key", "Invalid Idempotency-Key", detail)


def fingerprint(body: ReportCreate) -> str:
    """SHA-256 of the request's meaning, not its bytes.

    Key order, whitespace, `1.0` vs `1`, and an explicit `null` vs an omitted field do not change
    it, so a client that re-serialises its retry still matches. Any change to a real value does.
    """
    canonical = json.dumps(
        body.model_dump(mode="json", exclude_none=True),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(f"{_FINGERPRINT_VERSION}:{canonical}".encode()).hexdigest()


def same_fingerprint(stored: str, candidate: str) -> bool:
    """Constant-time comparison: a retry must not leak how much of a hash matched."""
    return hmac.compare_digest(stored.encode(), candidate.encode())


def reuse_problem() -> ProblemError:
    return ProblemError(
        422,
        "idempotency-key-reuse",
        "Idempotency-Key already used",
        f"This {HEADER} was used for a different request. Send a new key for a new report.",
    )


def in_progress_problem() -> ProblemError:
    return ProblemError(
        409,
        "idempotency-in-progress",
        "Request still in progress",
        "The first request with this key has not finished. Retry in a moment.",
        headers={"Retry-After": "1"},
    )
