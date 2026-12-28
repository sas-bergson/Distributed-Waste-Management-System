# Circuit Breaker & Retry Interface Specification (C-090A)

- **Objective:** Objective 3 (`services/requests/` — SPF Request Service)
- **Owner:** Temtsa Tecco-Munoh (`@teccomunoh`, ICTU20251295)
- **Module path:** `services/requests/app/resilience/circuit_breaker.py`
- **Test companion:** `C-090B` (edge-case & concurrency test suite)
- **Runtime:** Python 3.11+ standard library (zero added dependencies)

## 1. Purpose

Wraps outbound async service-to-service calls (for example `httpx` requests from
`services/requests/` to `services/notifications/` or external SPF webhooks) so
transient failures retry safely and prolonged outages fail fast.

## 2. States and Transitions

| State | Behavior | Exit condition |
|---|---|---|
| `CLOSED` | All calls execute; consecutive transient failures increment `failure_count`; a success resets `failure_count` to `0`. | `failure_count >= failure_threshold` -> `OPEN` |
| `OPEN` | Calls fail immediately with `CircuitOpenError` (no call invoked, no retry, no sleep). | On the next `execute()` call once `reset_timeout_seconds` has elapsed -> `HALF_OPEN` |
| `HALF_OPEN` | Up to `half_open_max_calls` concurrent probe calls execute; excess calls raise `CircuitOpenError(retry_after_seconds=0.0)`. | `half_open_success_threshold` consecutive probe successes -> `CLOSED`; any single retryable probe failure -> `OPEN` |

Transitions are evaluated lazily on the next `execute()` call (no background timer thread). Each state transition increments an internal epoch counter so late results from an earlier state/epoch cannot corrupt the current state.

## 3. Configuration & Defaults

### `CircuitBreakerConfig` (frozen dataclass; invalid values raise `ValueError`)
- `failure_threshold: int = 5` (`>= 1`)
- `reset_timeout_seconds: float = 30.0` (`> 0`)
- `half_open_max_calls: int = 1` (`>= 1`)
- `half_open_success_threshold: int = 1` (`>= 1`)

### `RetryConfig` (frozen dataclass; invalid values raise `ValueError`)
- `max_retries: int = 3` (`>= 0`; total attempts per `execute()` call is at most `1 + max_retries`)
- `base_delay_seconds: float = 0.1` (`>= 0`)
- `max_delay_seconds: float = 5.0` (`>= base_delay_seconds`)
- `jitter_ratio: float = 0.2` (`0.0 <= jitter_ratio <= 1.0`)

### Backoff formula (retry number `n` starts at `1`)
```text
capped = min(max_delay_seconds, base_delay_seconds * (2 ** (n - 1)))
delay  = capped                                        if jitter_ratio == 0
delay  = rng(capped * (1 - jitter_ratio), capped)      otherwise