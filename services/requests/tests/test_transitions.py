"""Allowed-transition table (ADR-0004 'Allowed transitions' and 'Invalid transition')."""

from itertools import product

import pytest

from app.errors import InvalidTransitionError
from app.transitions import (
    ACTIVE_STATES,
    ALLOWED_TRANSITIONS,
    TERMINAL_STATES,
    RequestState,
    check_transition,
    is_allowed,
)

S = RequestState

# Copied by hand from the ADR-0004 table so a change to the code must be
# matched by a deliberate change here.
EXPECTED_ALLOWED = {
    (S.REQUESTED, S.ASSIGNED),
    (S.REQUESTED, S.REJECTED),
    (S.REQUESTED, S.CANCELLED),
    (S.ASSIGNED, S.IN_PROGRESS),
    (S.ASSIGNED, S.REJECTED),
    (S.ASSIGNED, S.CANCELLED),
    (S.IN_PROGRESS, S.COLLECTED),
    (S.IN_PROGRESS, S.CANCELLED),
}


def test_every_state_has_a_row() -> None:
    assert set(ALLOWED_TRANSITIONS) == set(RequestState)


@pytest.mark.parametrize(("from_state", "to_state"), list(product(RequestState, RequestState)))
def test_table_matches_adr(from_state: RequestState, to_state: RequestState) -> None:
    assert is_allowed(from_state, to_state) == ((from_state, to_state) in EXPECTED_ALLOWED)


@pytest.mark.parametrize("state", sorted(TERMINAL_STATES))
def test_terminal_states_have_no_exit(state: RequestState) -> None:
    assert ALLOWED_TRANSITIONS[state] == frozenset()


def test_active_and_terminal_partition_all_states() -> None:
    assert ACTIVE_STATES.isdisjoint(TERMINAL_STATES)
    assert set(RequestState) == ACTIVE_STATES | TERMINAL_STATES


def test_collected_to_assigned_is_rejected_with_409() -> None:
    with pytest.raises(InvalidTransitionError) as exc:
        check_transition(S.COLLECTED, S.ASSIGNED)
    assert exc.value.status_code == 409
    assert exc.value.code == "INVALID_TRANSITION"


def test_skipping_in_progress_is_rejected() -> None:
    with pytest.raises(InvalidTransitionError):
        check_transition(S.ASSIGNED, S.COLLECTED)


def test_allowed_transition_passes() -> None:
    check_transition(S.REQUESTED, S.ASSIGNED)
