"""Smoke tests for the core circuit breaker and retry module (C-090A)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

# Allow running directly before services/requests/pyproject.toml exists
SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from app.resilience import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitOpenError,
    CircuitState,
    RetryConfig,
)


class FakeClock:
    """Deterministic monotonic clock for instant timeout simulation."""

    def __init__(self, start: float = 0.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _state(breaker: CircuitBreaker) -> CircuitState:
    return breaker.state


def _make_breaker(
    *,
    failure_threshold: int = 2,
    reset_timeout_seconds: float = 30.0,
    max_retries: int = 3,
    base_delay_seconds: float = 0.05,
) -> tuple[CircuitBreaker, FakeClock, list[float]]:
    clock = FakeClock()
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)

    breaker = CircuitBreaker(
        "notifications-svc",
        breaker_config=CircuitBreakerConfig(
            failure_threshold=failure_threshold,
            reset_timeout_seconds=reset_timeout_seconds,
        ),
        retry_config=RetryConfig(
            max_retries=max_retries,
            base_delay_seconds=base_delay_seconds,
            max_delay_seconds=1.0,
            jitter_ratio=0.0,
        ),
        clock=clock,
        sleep=fake_sleep,
    )
    return breaker, clock, delays


def test_closed_call_succeeds_without_retries() -> None:
    breaker, _, delays = _make_breaker()
    attempts = 0

    async def ok_call() -> str:
        nonlocal attempts
        attempts += 1
        return "ok"

    result = asyncio.run(breaker.execute(ok_call))

    assert result == "ok"
    assert attempts == 1
    assert delays == []
    assert breaker.state is CircuitState.CLOSED


def test_retries_transient_error_then_recovers() -> None:
    breaker, _, delays = _make_breaker(failure_threshold=3, max_retries=2)
    attempts = 0

    async def flaky_call() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ConnectionError("temporary failure")
        return "recovered"

    result = asyncio.run(breaker.execute(flaky_call))

    assert result == "recovered"
    assert attempts == 3
    assert delays == [0.05, 0.1]
    assert breaker.state is CircuitState.CLOSED
    assert breaker.failure_count == 0


def test_non_retryable_error_fails_without_retry_or_tripping() -> None:
    breaker, _, delays = _make_breaker(failure_threshold=1, max_retries=3)
    attempts = 0

    async def bad_request() -> str:
        nonlocal attempts
        attempts += 1
        raise ValueError("invalid payload")

    with pytest.raises(ValueError, match="invalid payload"):
        asyncio.run(breaker.execute(bad_request))

    assert attempts == 1
    assert delays == []
    assert breaker.state is CircuitState.CLOSED


def test_opens_after_failure_threshold_and_fails_fast() -> None:
    breaker, _, delays = _make_breaker(failure_threshold=2, max_retries=3)
    attempts = 0

    async def failing_call() -> str:
        nonlocal attempts
        attempts += 1
        raise TimeoutError("downstream timeout")

    with pytest.raises(TimeoutError):
        asyncio.run(breaker.execute(failing_call))

    # Stops immediately once threshold opens the circuit (no retry after open)
    assert attempts == 2
    assert delays == [0.05]
    assert breaker.state is CircuitState.OPEN

    with pytest.raises(CircuitOpenError) as exc_info:
        asyncio.run(breaker.execute(failing_call))

    assert exc_info.value.retry_after_seconds == pytest.approx(30.0)
    assert attempts == 2


def test_half_open_probe_recovers_to_closed() -> None:
    breaker, clock, _ = _make_breaker(failure_threshold=2, reset_timeout_seconds=30.0)

    async def failing_call() -> str:
        raise TimeoutError("down")

    async def healthy_call() -> str:
        return "healthy"

    with pytest.raises(TimeoutError):
        asyncio.run(breaker.execute(failing_call))
    assert _state(breaker) is CircuitState.OPEN

    clock.advance(30.0)
    result = asyncio.run(breaker.execute(healthy_call))

    assert result == "healthy"
    assert _state(breaker) is CircuitState.CLOSED
    assert breaker.failure_count == 0


def test_half_open_failed_probe_reopens_without_retry() -> None:
    breaker, clock, delays = _make_breaker(
        failure_threshold=2, reset_timeout_seconds=30.0, max_retries=3
    )
    attempts = 0

    async def failing_call() -> str:
        nonlocal attempts
        attempts += 1
        raise TimeoutError("still down")

    with pytest.raises(TimeoutError):
        asyncio.run(breaker.execute(failing_call))
    assert attempts == 2
    assert delays == [0.05]

    clock.advance(30.0)
    with pytest.raises(TimeoutError):
        asyncio.run(breaker.execute(failing_call))

    # Probe ran once, failed, and reopened immediately with no extra sleep
    assert attempts == 3
    assert delays == [0.05]
    assert breaker.state is CircuitState.OPEN

    with pytest.raises(CircuitOpenError) as exc_info:
        asyncio.run(breaker.execute(failing_call))
    assert exc_info.value.retry_after_seconds == pytest.approx(30.0)
