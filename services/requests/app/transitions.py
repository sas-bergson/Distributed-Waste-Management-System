"""SPF request states and the allowed-transition table from ADR-0004.

Every feature that changes a request's state (31, 33, 34, 35) checks its
transition here before running the compare-and-swap update in `app.cas`.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from app.errors import InvalidTransitionError


class RequestState(StrEnum):
    REQUESTED = "REQUESTED"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COLLECTED = "COLLECTED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


# A location may have at most one request in one of these states (ADR-0004).
ACTIVE_STATES: frozenset[RequestState] = frozenset(
    {RequestState.REQUESTED, RequestState.ASSIGNED, RequestState.IN_PROGRESS}
)

TERMINAL_STATES: frozenset[RequestState] = frozenset(
    {RequestState.COLLECTED, RequestState.REJECTED, RequestState.CANCELLED}
)

# ADR-0004 "Allowed transitions". Creation (-> REQUESTED) is not a transition:
# it is the INSERT done by Feature 30. There are no backward transitions.
ALLOWED_TRANSITIONS: Mapping[RequestState, frozenset[RequestState]] = {
    RequestState.REQUESTED: frozenset(
        {RequestState.ASSIGNED, RequestState.REJECTED, RequestState.CANCELLED}
    ),
    RequestState.ASSIGNED: frozenset(
        {RequestState.IN_PROGRESS, RequestState.REJECTED, RequestState.CANCELLED}
    ),
    RequestState.IN_PROGRESS: frozenset({RequestState.COLLECTED, RequestState.CANCELLED}),
    RequestState.COLLECTED: frozenset(),
    RequestState.REJECTED: frozenset(),
    RequestState.CANCELLED: frozenset(),
}


def is_allowed(from_state: RequestState, to_state: RequestState) -> bool:
    return to_state in ALLOWED_TRANSITIONS[from_state]


def check_transition(from_state: RequestState, to_state: RequestState) -> None:
    """Raise `InvalidTransitionError` (409) unless the transition is in the table."""
    if not is_allowed(from_state, to_state):
        raise InvalidTransitionError(
            f"A request cannot move from {from_state.value} to {to_state.value}."
        )
