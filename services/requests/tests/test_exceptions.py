"""Cancel and reject guards (Feature 34, ADR-0004 'Allowed transitions')."""

from __future__ import annotations

import pytest

from app.errors import (
    EmergencyRequiredError,
    ForbiddenActionError,
    InvalidReasonError,
    InvalidTransitionError,
    ReasonRequiredError,
    RequestServiceError,
)
from app.exceptions import (
    Actor,
    CancelReason,
    RejectReason,
    RequestSnapshot,
    plan_cancel,
    plan_reject,
)
from app.transitions import RequestState

S = RequestState

OWNER = Actor(user_id="citizen-1", role="citizen")
OTHER_CITIZEN = Actor(user_id="citizen-2", role="citizen")
FIELD_AGENT = Actor(user_id="agent-1", role="field_agent")
OPERATOR = Actor(user_id="operator-1", role="operator")
ADMIN = Actor(user_id="admin-1", role="admin")


def snapshot(state: RequestState, *, requested_by: str = "citizen-1") -> RequestSnapshot:
    return RequestSnapshot(requested_by=requested_by, state=state)


@pytest.mark.parametrize(
    ("actor", "state"),
    [
        (OWNER, S.REQUESTED),
        (OPERATOR, S.REQUESTED),
        (OPERATOR, S.ASSIGNED),
        (ADMIN, S.ASSIGNED),
        (OPERATOR, S.IN_PROGRESS),
    ],
)
def test_cancel_is_allowed_for_an_authorised_actor(actor: Actor, state: RequestState) -> None:
    transition = plan_cancel(actor, snapshot(state), emergency=state is S.IN_PROGRESS)
    assert transition.to_state is S.CANCELLED
    assert transition.reason_code == CancelReason.NO_LONGER_NEEDED.value


def test_cancel_keeps_the_supplied_reason_and_note() -> None:
    transition = plan_cancel(
        OWNER,
        snapshot(S.REQUESTED),
        reason_code=CancelReason.DUPLICATE_REQUEST.value,
        note="The same location was reported twice.",
    )
    assert transition.reason_code == "DUPLICATE_REQUEST"
    assert transition.note == "The same location was reported twice."


def test_cancel_in_progress_records_the_emergency_flag() -> None:
    transition = plan_cancel(
        OPERATOR,
        snapshot(S.IN_PROGRESS),
        reason_code=CancelReason.EMERGENCY.value,
        emergency=True,
    )
    assert transition.to_state is S.CANCELLED
    assert transition.emergency is True
    assert transition.reason_code == "EMERGENCY"


@pytest.mark.parametrize(
    ("actor", "state", "error", "status", "code"),
    [
        (OTHER_CITIZEN, S.REQUESTED, ForbiddenActionError, 403, "FORBIDDEN"),
        (FIELD_AGENT, S.REQUESTED, ForbiddenActionError, 403, "FORBIDDEN"),
        (OWNER, S.ASSIGNED, ForbiddenActionError, 403, "FORBIDDEN"),
        (OWNER, S.IN_PROGRESS, ForbiddenActionError, 403, "FORBIDDEN"),
        (OPERATOR, S.IN_PROGRESS, EmergencyRequiredError, 422, "EMERGENCY_REQUIRED"),
        (OPERATOR, S.COLLECTED, InvalidTransitionError, 409, "INVALID_TRANSITION"),
        (OWNER, S.CANCELLED, InvalidTransitionError, 409, "INVALID_TRANSITION"),
        (OWNER, S.REJECTED, InvalidTransitionError, 409, "INVALID_TRANSITION"),
    ],
)
def test_cancel_is_refused_with_the_documented_error(
    actor: Actor,
    state: RequestState,
    error: type[RequestServiceError],
    status: int,
    code: str,
) -> None:
    with pytest.raises(error) as exc:
        plan_cancel(actor, snapshot(state))
    assert exc.value.status_code == status
    assert exc.value.code == code


def test_cancel_with_an_unknown_reason_is_a_validation_error() -> None:
    with pytest.raises(InvalidReasonError) as exc:
        plan_cancel(OWNER, snapshot(S.REQUESTED), reason_code="BECAUSE")
    assert exc.value.status_code == 422
    assert exc.value.code == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("actor", "state"),
    [
        (OPERATOR, S.REQUESTED),
        (OPERATOR, S.ASSIGNED),
        (ADMIN, S.REQUESTED),
        (ADMIN, S.ASSIGNED),
    ],
)
def test_reject_is_allowed_before_work_starts(actor: Actor, state: RequestState) -> None:
    transition = plan_reject(
        actor,
        snapshot(state),
        reason_code=RejectReason.SPF_UNAVAILABLE.value,
        note="No truck available today.",
    )
    assert transition.to_state is S.REJECTED
    assert transition.reason_code == "SPF_UNAVAILABLE"
    assert transition.note == "No truck available today."
    assert transition.emergency is False


def test_reject_without_a_reason_is_refused() -> None:
    with pytest.raises(ReasonRequiredError) as exc:
        plan_reject(OPERATOR, snapshot(S.REQUESTED))
    assert exc.value.status_code == 422
    assert exc.value.code == "REASON_REQUIRED"


def test_reject_with_a_blank_reason_is_refused() -> None:
    with pytest.raises(ReasonRequiredError):
        plan_reject(OPERATOR, snapshot(S.REQUESTED), reason_code="   ")


def test_reject_with_an_unknown_reason_is_a_validation_error() -> None:
    with pytest.raises(InvalidReasonError) as exc:
        plan_reject(OPERATOR, snapshot(S.REQUESTED), reason_code="NOT_A_REASON")
    assert exc.value.status_code == 422
    assert exc.value.code == "VALIDATION_ERROR"


@pytest.mark.parametrize("actor", [OWNER, OTHER_CITIZEN, FIELD_AGENT])
def test_reject_is_reserved_to_the_spf_side(actor: Actor) -> None:
    with pytest.raises(ForbiddenActionError) as exc:
        plan_reject(actor, snapshot(S.REQUESTED), reason_code="SPF_UNAVAILABLE")
    assert exc.value.status_code == 403
    assert exc.value.code == "FORBIDDEN"


@pytest.mark.parametrize("state", [S.IN_PROGRESS, S.COLLECTED, S.REJECTED, S.CANCELLED])
def test_reject_after_work_starts_is_an_invalid_transition(state: RequestState) -> None:
    with pytest.raises(InvalidTransitionError) as exc:
        plan_reject(OPERATOR, snapshot(state), reason_code="SPF_UNAVAILABLE")
    assert exc.value.status_code == 409
    assert exc.value.code == "INVALID_TRANSITION"


def test_reject_in_progress_reports_the_transition_before_the_role() -> None:
    """A citizen rejecting an in-progress request learns the transition is invalid."""
    with pytest.raises(InvalidTransitionError):
        plan_reject(OWNER, snapshot(S.IN_PROGRESS), reason_code="SPF_UNAVAILABLE")
