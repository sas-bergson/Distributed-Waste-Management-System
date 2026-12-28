"""Reusable async circuit breaker and exponential-backoff retry wrapper (C-090A).

Designed for outbound service-to-service calls inside `services/requests/` (Obj. 3).
Uses only the Python 3.11+ standard library and accepts injectable clock, sleep, and
random functions so tests can run deterministically without real delays.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TypeVar

T = TypeVar("T")

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 502, 503, 504})


class CircuitState(StrEnum):
    """Lifecycle states of a circuit breaker."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(RuntimeError):
    """Raised immediately when a call is rejected by an open or full half-open circuit."""

    def __init__(self, service_name: str, retry_after_seconds: float) -> None:
        self.service_name = service_name
        self.retry_after_seconds = max(0.0, retry_after_seconds)
        super().__init__(
            f"Circuit for '{service_name}' is unavailable; "
            f"retry after {self.retry_after_seconds:.2f}s."
        )


@dataclass(frozen=True, slots=True)
class CircuitBreakerConfig:
    """Thresholds controlling circuit-breaker state transitions."""

    failure_threshold: int = 5
    reset_timeout_seconds: float = 30.0
    half_open_max_calls: int = 1
    half_open_success_threshold: int = 1

    def __post_init__(self) -> None:
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if self.reset_timeout_seconds <= 0:
            raise ValueError("reset_timeout_seconds must be > 0")
        if self.half_open_max_calls < 1:
            raise ValueError("half_open_max_calls must be >= 1")
        if self.half_open_success_threshold < 1:
            raise ValueError("half_open_success_threshold must be >= 1")


@dataclass(frozen=True, slots=True)
class RetryConfig:
    """Bounded retry count and exponential-backoff settings."""

    max_retries: int = 3
    base_delay_seconds: float = 0.1
    max_delay_seconds: float = 5.0
    jitter_ratio: float = 0.2

    def __post_init__(self) -> None:
        if self.max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        if self.base_delay_seconds < 0:
            raise ValueError("base_delay_seconds must be >= 0")
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds must be >= base_delay_seconds")
        if not 0.0 <= self.jitter_ratio <= 1.0:
            raise ValueError("jitter_ratio must be between 0.0 and 1.0")

    def delay_for_retry(
        self,
        retry_number: int,
        rng: Callable[[float, float], float] = random.uniform,
    ) -> float:
        """Compute exponential backoff delay (with optional bounded jitter)."""
        if retry_number < 1:
            raise ValueError("retry_number must be >= 1")
        exponent = retry_number - 1
        capped = min(
            self.max_delay_seconds,
            self.base_delay_seconds * (2**exponent),
        )
        if self.jitter_ratio == 0.0 or capped == 0.0:
            return capped
        lower_bound = capped * (1.0 - self.jitter_ratio)
        return rng(lower_bound, capped)


def default_is_retryable(exc: BaseException) -> bool:
    """Classify transient network errors and 429/502/503/504 statuses as retryable."""
    if isinstance(exc, CircuitOpenError):
        return False
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True

    # Support HTTP client errors carrying status_code directly or on `.response`
    direct_status: object = getattr(exc, "status_code", None)
    if isinstance(direct_status, int):
        return direct_status in RETRYABLE_STATUS_CODES

    response: object = getattr(exc, "response", None)
    response_status: object = getattr(response, "status_code", None)
    if isinstance(response_status, int):
        return response_status in RETRYABLE_STATUS_CODES

    return False


class CircuitBreaker:
    """Async circuit breaker with bounded retries and single-loop atomic transitions.

    Not intended to be shared across multiple OS threads.
    """

    def __init__(
        self,
        service_name: str,
        *,
        breaker_config: CircuitBreakerConfig | None = None,
        retry_config: RetryConfig | None = None,
        is_retryable: Callable[[BaseException], bool] = default_is_retryable,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
    ) -> None:
        if not service_name.strip():
            raise ValueError("service_name must be a non-empty string")
        self._service_name = service_name
        self._breaker_config = breaker_config or CircuitBreakerConfig()
        self._retry_config = retry_config or RetryConfig()
        self._is_retryable = is_retryable
        self._clock = clock
        self._sleep = sleep
        self._rng = rng

        self._state: CircuitState = CircuitState.CLOSED
        self._failure_count: int = 0
        self._opened_at: float | None = None
        self._half_open_in_flight: int = 0
        self._half_open_successes: int = 0
        # Incremented on every state transition to ignore stale in-flight completions
        self._epoch: int = 0

    @property
    def state(self) -> CircuitState:
        """Return the current state machine value (transitions lazily on execute)."""
        return self._state

    @property
    def failure_count(self) -> int:
        """Return consecutive transient failures recorded in the CLOSED state."""
        return self._failure_count

    async def execute(self, func: Callable[[], Awaitable[T]]) -> T:
        """Run ``func`` under circuit-breaker protection with bounded retries."""
        retries_used = 0
        while True:
            is_probe, epoch = self._before_call()
            try:
                result = await func()
            except Exception as exc:
                if not self._is_retryable(exc):
                    if is_probe:
                        self._release_probe(epoch)
                    raise

                circuit_opened = self._on_failure(is_probe, epoch)
                if circuit_opened or retries_used >= self._retry_config.max_retries:
                    raise

                retries_used += 1
                delay = self._retry_config.delay_for_retry(retries_used, self._rng)
                await self._sleep(delay)
            except BaseException:
                # Preserve asyncio.CancelledError without counting it as a failure
                if is_probe:
                    self._release_probe(epoch)
                raise
            else:
                self._on_success(is_probe, epoch)
                return result

    def _before_call(self) -> tuple[bool, int]:
        now = self._clock()

        if self._state is CircuitState.OPEN:
            opened_at = now if self._opened_at is None else self._opened_at
            elapsed = now - opened_at
            if elapsed < self._breaker_config.reset_timeout_seconds:
                retry_after = self._breaker_config.reset_timeout_seconds - elapsed
                raise CircuitOpenError(self._service_name, retry_after)

            # Cooldown elapsed: transition lazily to HALF_OPEN and admit this probe
            self._state = CircuitState.HALF_OPEN
            self._opened_at = None
            self._half_open_in_flight = 1
            self._half_open_successes = 0
            self._epoch += 1
            return True, self._epoch

        if self._state is CircuitState.HALF_OPEN:
            if self._half_open_in_flight >= self._breaker_config.half_open_max_calls:
                raise CircuitOpenError(self._service_name, retry_after_seconds=0.0)
            self._half_open_in_flight += 1
            return True, self._epoch

        return False, self._epoch

    def _on_success(self, is_probe: bool, epoch: int) -> None:
        if epoch != self._epoch:
            return

        if is_probe:
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            self._half_open_successes += 1
            if (
                self._half_open_successes
                >= self._breaker_config.half_open_success_threshold
            ):
                self._transition_closed()
            return

        self._failure_count = 0

    def _on_failure(self, is_probe: bool, epoch: int) -> bool:
        if epoch != self._epoch:
            return self._state is CircuitState.OPEN

        if is_probe:
            self._transition_open()
            return True

        self._failure_count += 1
        if self._failure_count >= self._breaker_config.failure_threshold:
            self._transition_open()
            return True
        return False

    def _release_probe(self, epoch: int) -> None:
        if epoch == self._epoch and self._state is CircuitState.HALF_OPEN:
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)

    def _transition_open(self) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = self._clock()
        self._half_open_in_flight = 0
        self._half_open_successes = 0
        self._epoch += 1

    def _transition_closed(self) -> None:
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at = None
        self._half_open_in_flight = 0
        self._half_open_successes = 0
        self._epoch += 1
