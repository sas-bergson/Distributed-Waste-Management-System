"""Cancel and reject guards for SPF requests (Feature 34, ADR-0004).

The module is pure domain logic: no database, no HTTP framework. The endpoint
that Feature 30's FastAPI skeleton will carry calls `plan_cancel` or
`plan_reject`, then runs the shared compare-and-swap update from `app.cas`
with the returned target state. Keeping the guards here means the rules can
be tested without a database and reused by the audit insert (Feature 31),
which records the same reason code.

Rules enforced (ADR-0004, "Allowed transitions"):

* `REQUESTED -> REJECTED` requires a reason.
* `REQUESTED -> CANCELLED` is reserved to the request owner.
* `ASSIGNED -> REJECTED` is the SPF declining after assignment.
* `ASSIGNED -> CANCELLED` is reserved to the request owner.
* `IN_PROGRESS -> CANCELLED` is an emergency-only transition.

The role vocabulary is the gateway's provisional list (`admin`, `operator`,
`field_agent`, `reporter`, `citizen`). The final list is owned by Features 12
and 16; only `operator`/`admin` are used here because they are the roles that
act on the SPF side.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TypeVar

from app.errors import (
    EmergencyRequiredError,
    ForbiddenActionError,
    InvalidReasonError,
    ReasonRequiredError,
)
from app.transitions import RequestState, check_transition


class CancelReason(StrEnum):
    NO_LONGER_NEEDED = "NO_LONGER_NEEDED"
    DUPLICATE_REQUEST = "DUPLICATE_REQUEST"
    WRONG_LOCATION = "WRONG_LOCATION"
    EMERGENCY = "EMERGENCY"
    OTHER = "OTHER"


class RejectReason(StrEnum):
    SPF_UNAVAILABLE = "SPF_UNAVAILABLE"
    CAPACITY_EXCEEDED = "CAPACITY_EXCEEDED"
    LOCATION_INACCESSIBLE = "LOCATION_INACCESSIBLE"
    DUPLICATE_REQUEST = "DUPLICATE_REQUEST"
    OTHER = "OTHER"


# Roles that act for the SPF (or administer the tenant). A citizen is never
# allowed to reject, and may only cancel their own request while it is still
# unassigned.
OPERATOR_ROLES: frozenset[str] = frozenset({"operator", "admin"})

# A citizen owner may cancel only before the SPF has accepted the request.
OWNER_CANCELLABLE_STATES: frozenset[RequestState] = frozenset({RequestState.REQUESTED})

# An operator may cancel any active request; IN_PROGRESS additionally needs
# `emergency=True`.
OPERATOR_CANCELLABLE_STATES: frozenset[RequestState] = frozenset(
    {RequestState.REQUESTED, RequestState.ASSIGNED, RequestState.IN_PROGRESS}
)

# The SPF may decline only before work has started.
REJECTABLE_STATES: frozenset[RequestState] = frozenset(
    {RequestState.REQUESTED, RequestState.ASSIGNED}
)


@dataclass(frozen=True)
class Actor:
    """The authenticated caller, taken from the verified JWT (ADR-0001)."""

    user_id: str
    role: str


@dataclass(frozen=True)
class RequestSnapshot:
    """The fields of a request row the guards need before the CAS update."""

    requested_by: str
    state: RequestState


@dataclass(frozen=True)
class ExceptionTransition:
    """What the caller must write: target state plus the audit fields."""

    to_state: RequestState
    reason_code: str
    note: str | None = None
    emergency: bool = False


E = TypeVar("E", bound=StrEnum)


def _parse_reason(enum_cls: type[E], value: str | None, *, default: E | None = None) -> E:
    """Return the reason as an enum member, or raise the documented 422."""
    if value is None or not value.strip():
        if default is not None:
            return default
        raise ReasonRequiredError("reason_code is required.")
    try:
        return enum_cls(value)
    except ValueError as exc:
        allowed = ", ".join(member.value for member in enum_cls)
        raise InvalidReasonError(f"reason_code must be one of: {allowed}.") from exc


def plan_cancel(
    actor: Actor,
    request: RequestSnapshot,
    *,
    reason_code: str | None = None,
    note: str | None = None,
    emergency: bool = False,
) -> ExceptionTransition:
    """Authorise a cancellation and describe the audit fields.

    Raises `InvalidTransitionError` (409) for a terminal or otherwise
    non-cancellable state, `ForbiddenActionError` (403) for a caller who may
    not cancel, `EmergencyRequiredError` (422) for an `IN_PROGRESS` request
    without `emergency=True`, and `InvalidReasonError` (422) for an unknown
    reason code.
    """
    # Terminal states are rejected before authorisation so that a doomed
    # action always reports the state conflict, not a misleading 403.
    check_transition(request.state, RequestState.CANCELLED)

    if actor.role in OPERATOR_ROLES:
        if request.state not in OPERATOR_CANCELLABLE_STATES:
            raise ForbiddenActionError("Only an operator may cancel an active request.")
    elif request.state is RequestState.IN_PROGRESS:
        raise ForbiddenActionError("Only an operator may cancel a request that is in progress.")
    elif actor.user_id != request.requested_by:
        raise ForbiddenActionError("Only the request owner may cancel it.")
    elif request.state not in OWNER_CANCELLABLE_STATES:
        raise ForbiddenActionError(
            "A request can be cancelled by its owner only before the SPF accepts it."
        )

    if request.state is RequestState.IN_PROGRESS and not emergency:
        raise EmergencyRequiredError("Cancelling a request in progress requires emergency=true.")

    reason = _parse_reason(CancelReason, reason_code, default=CancelReason.NO_LONGER_NEEDED)
    return ExceptionTransition(
        to_state=RequestState.CANCELLED,
        reason_code=reason.value,
        note=note,
        emergency=emergency,
    )


def plan_reject(
    actor: Actor,
    request: RequestSnapshot,
    *,
    reason_code: str | None = None,
    note: str | None = None,
) -> ExceptionTransition:
    """Authorise a rejection and describe the audit fields.

    Rejection is reserved to the SPF side (`operator`/`admin`), is allowed
    only from `REQUESTED` or `ASSIGNED`, and always requires a reason.
    """
    check_transition(request.state, RequestState.REJECTED)

    if request.state not in REJECTABLE_STATES:
        raise ForbiddenActionError("The SPF may decline a request only before work starts.")
    if actor.role not in OPERATOR_ROLES:
        raise ForbiddenActionError("Only an operator may reject a request.")

    reason = _parse_reason(RejectReason, reason_code)
    return ExceptionTransition(
        to_state=RequestState.REJECTED,
        reason_code=reason.value,
        note=note,
    )
