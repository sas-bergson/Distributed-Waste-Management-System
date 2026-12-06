"""Compare-and-swap (CAS) helpers for SPF request transitions (ADR-0004).

A transition succeeds only if the row is still in the expected state AND at
the version the client last read. The check is the WHERE clause of a single
UPDATE: no transition may read, decide in Python, then write separately.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.errors import (
    InvalidIfMatchError,
    PreconditionRequiredError,
    RequestNotFoundError,
    RequestStateConflictError,
)
from app.transitions import RequestState

# Run inside the same transaction as the audit-row insert (Feature 31).
# tenant_id comes from the verified JWT, never from client input.
CAS_UPDATE_SQL = """
UPDATE requests.spf_requests
   SET state       = :to_state,
       provider_id = COALESCE(:provider_id, provider_id),
       version     = version + 1,
       updated_at  = now()
 WHERE id        = :request_id
   AND tenant_id = :tenant_id
   AND state     = :from_state
   AND version   = :expected_version
RETURNING version
""".strip()

_STRONG_ETAG = re.compile(r'^"([1-9][0-9]{0,9})"$')


def format_etag(version: int) -> str:
    """Render a version as the strong ETag sent on every read and write, e.g. '"3"'."""
    if version < 1:
        raise ValueError("version starts at 1")
    return f'"{version}"'


def parse_if_match(header: str | None) -> int:
    """Return the expected version from an If-Match header.

    Missing -> 428 PRECONDITION_REQUIRED; malformed (weak tag, '*', several
    tags, not a positive integer) -> 400 VALIDATION_ERROR.
    """
    if header is None or not header.strip():
        raise PreconditionRequiredError("If-Match is required for state transitions.")
    match = _STRONG_ETAG.fullmatch(header.strip())
    if match is None:
        raise InvalidIfMatchError('If-Match must be one strong ETag such as "3".')
    return int(match.group(1))


@dataclass(frozen=True)
class CurrentRow:
    """The request as re-read within the caller's tenant after a CAS miss."""

    state: RequestState
    version: int


def cas_miss_error(
    request_id: str, current: CurrentRow | None
) -> RequestNotFoundError | RequestStateConflictError:
    """Turn 'UPDATE changed 0 rows' into the error ADR-0004 prescribes.

    Not found in the tenant -> 404 (other tenants' ids are not revealed).
    Found -> 409 REQUEST_STATE_CONFLICT with the current state and version.
    """
    if current is None:
        return RequestNotFoundError(f"Request {request_id} not found.")
    return RequestStateConflictError(
        f"Request {request_id} was changed by someone else. It is now {current.state.value}.",
        current_state=current.state.value,
        current_version=current.version,
    )
