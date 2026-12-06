"""Multi-tenant Idempotency-Key store and ASGI middleware (Objective 1, Feature 20)."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

PROBLEM_BASE = "https://dwms.example/problems/"
IDEMPOTENCY_HEADER = "Idempotency-Key"
REPLAYED_HEADER = "Idempotency-Replayed"
DEFAULT_TTL_SECONDS = 86_400
DEFAULT_LOCK_TTL_SECONDS = 30
_KEY_PATTERN = re.compile(r"^[\x21-\x7E]{1,255}$")
_REPLAYABLE_HEADERS = frozenset({"location", "etag", "content-type", "cache-control"})


class AcquireOutcome(StrEnum):
    ACQUIRED = "acquired"
    REPLAY = "replay"
    IN_PROGRESS = "in_progress"
    PAYLOAD_MISMATCH = "payload_mismatch"


@dataclass(frozen=True, slots=True)
class StoredResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes


@dataclass(frozen=True, slots=True)
class AcquireResult:
    outcome: AcquireOutcome
    response: StoredResponse | None = None


class IdempotencyStore(Protocol):
    async def acquire(
        self, storage_key: str, payload_hash: str, lock_ttl_seconds: int
    ) -> AcquireResult: ...

    async def complete(
        self, storage_key: str, payload_hash: str, response: StoredResponse, ttl_seconds: int
    ) -> None: ...

    async def release(self, storage_key: str) -> None: ...


class AsyncRedisLike(Protocol):
    async def set(
        self, name: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> bool | None: ...

    async def get(self, name: str) -> str | bytes | None: ...

    async def delete(self, *names: str) -> int: ...


def validate_idempotency_key(raw_key: str) -> str | None:
    """Return stripped key if valid (1..255 printable ASCII), else None."""
    key = raw_key.strip()
    if not _KEY_PATTERN.fullmatch(key):
        return None
    return key


def compute_payload_hash(raw_body: bytes) -> str:
    """Canonicalize JSON object key order before SHA-256 hashing."""
    normalized = raw_body
    if raw_body:
        try:
            parsed: Any = json.loads(raw_body.decode("utf-8"))
            normalized = json.dumps(
                parsed, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        except (UnicodeDecodeError, json.JSONDecodeError):
            normalized = raw_body
    return hashlib.sha256(normalized).hexdigest()


def build_storage_key(
    *, tenant_id: str, actor_id: str, method: str, path: str, idempotency_key: str
) -> str:
    """Scope idempotency records strictly by tenant, actor, method, and endpoint path."""
    key_digest = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
    return f"dwms:idempotency:{tenant_id}:{actor_id}:{method.upper()}:{path}:{key_digest}"


def _encode_record(*, state: str, payload_hash: str, response: StoredResponse | None = None) -> str:
    payload: dict[str, Any] = {"state": state, "payload_hash": payload_hash}
    if response is not None:
        payload["status_code"] = response.status_code
        payload["headers"] = response.headers
        payload["body_b64"] = base64.b64encode(response.body).decode("ascii")
    return json.dumps(payload, separators=(",", ":"))


def _decode_record(raw: str | bytes) -> tuple[str, str, StoredResponse | None]:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    data: dict[str, Any] = json.loads(text)
    state = str(data["state"])
    payload_hash = str(data["payload_hash"])
    if state != "completed":
        return state, payload_hash, None
    stored = StoredResponse(
        status_code=int(data["status_code"]),
        headers={str(k): str(v) for k, v in dict(data.get("headers", {})).items()},
        body=base64.b64decode(str(data.get("body_b64", ""))),
    )
    return state, payload_hash, stored


@dataclass(slots=True)
class _MemoryEntry:
    state: str
    payload_hash: str
    expires_at: float
    response: StoredResponse | None = None


class InMemoryIdempotencyStore:
    """Async-safe in-memory idempotency store with monotonic TTL expiry."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = asyncio.Lock()
        self._entries: dict[str, _MemoryEntry] = {}

    async def acquire(
        self, storage_key: str, payload_hash: str, lock_ttl_seconds: int
    ) -> AcquireResult:
        async with self._lock:
            now = self._clock()
            existing = self._entries.get(storage_key)
            if existing is not None and existing.expires_at <= now:
                del self._entries[storage_key]
                existing = None

            if existing is None:
                self._entries[storage_key] = _MemoryEntry(
                    state="in_progress",
                    payload_hash=payload_hash,
                    expires_at=now + lock_ttl_seconds,
                )
                return AcquireResult(AcquireOutcome.ACQUIRED)

            if existing.payload_hash != payload_hash:
                return AcquireResult(AcquireOutcome.PAYLOAD_MISMATCH)
            if existing.state == "in_progress" or existing.response is None:
                return AcquireResult(AcquireOutcome.IN_PROGRESS)
            return AcquireResult(AcquireOutcome.REPLAY, existing.response)

    async def complete(
        self, storage_key: str, payload_hash: str, response: StoredResponse, ttl_seconds: int
    ) -> None:
        async with self._lock:
            self._entries[storage_key] = _MemoryEntry(
                state="completed",
                payload_hash=payload_hash,
                expires_at=self._clock() + ttl_seconds,
                response=response,
            )

    async def release(self, storage_key: str) -> None:
        async with self._lock:
            self._entries.pop(storage_key, None)


class RedisIdempotencyStore:
    """Multi-replica Redis store using atomic SET NX EX locks (`Deploy = M`)."""

    def __init__(self, redis_client: AsyncRedisLike) -> None:
        self._redis = redis_client

    async def acquire(
        self, storage_key: str, payload_hash: str, lock_ttl_seconds: int
    ) -> AcquireResult:
        pending = _encode_record(state="in_progress", payload_hash=payload_hash)
        for _ in range(2):
            acquired = await self._redis.set(storage_key, pending, nx=True, ex=lock_ttl_seconds)
            if acquired:
                return AcquireResult(AcquireOutcome.ACQUIRED)
            raw = await self._redis.get(storage_key)
            if raw is None:
                continue
            state, stored_hash, stored_response = _decode_record(raw)
            if stored_hash != payload_hash:
                return AcquireResult(AcquireOutcome.PAYLOAD_MISMATCH)
            if state == "in_progress" or stored_response is None:
                return AcquireResult(AcquireOutcome.IN_PROGRESS)
            return AcquireResult(AcquireOutcome.REPLAY, stored_response)
        return AcquireResult(AcquireOutcome.IN_PROGRESS)

    async def complete(
        self, storage_key: str, payload_hash: str, response: StoredResponse, ttl_seconds: int
    ) -> None:
        completed = _encode_record(state="completed", payload_hash=payload_hash, response=response)
        await self._redis.set(storage_key, completed, ex=ttl_seconds)

    async def release(self, storage_key: str) -> None:
        await self._redis.delete(storage_key)


def default_jwt_scope_resolver(request: Request) -> tuple[str, str]:
    """Extract (tenant_id, sub) from verified request.state.user or JWT claims for key scoping."""
    user = getattr(request.state, "user", None)
    if user is not None:
        return str(getattr(user, "tenant_id", "default")), str(getattr(user, "sub", "anonymous"))

    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        parts = auth_header[7:].strip().split(".")
        if len(parts) == 3:
            padded = parts[1] + "=" * (-len(parts[1]) % 4)
            try:
                claims: dict[str, Any] = json.loads(
                    base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
                )
                tenant = str(claims.get("tenant_id") or "default")
                actor = str(claims.get("sub") or "anonymous")
                return tenant, actor
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                pass
    return "default", "anonymous"


def _problem_response(
    status: int,
    slug: str,
    title: str,
    instance: str,
    detail: str,
    *,
    errors: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": PROBLEM_BASE + slug,
        "title": title,
        "status": status,
        "detail": detail,
        "instance": instance,
    }
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(
        body, status_code=status, headers=headers, media_type="application/problem+json"
    )


class IdempotencyMiddleware:
    """ASGI middleware enforcing Idempotency-Key retry safety on mutating POST routes."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        store: IdempotencyStore,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        lock_ttl_seconds: int = DEFAULT_LOCK_TTL_SECONDS,
        methods: frozenset[str] = frozenset({"POST"}),
        scope_resolver: Callable[[Request], tuple[str, str]] = default_jwt_scope_resolver,
    ) -> None:
        self._app = app
        self._store = store
        self._ttl_seconds = ttl_seconds
        self._lock_ttl_seconds = lock_ttl_seconds
        self._methods = methods
        self._scope_resolver = scope_resolver

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        method = str(scope.get("method", "")).upper()
        headers = Headers(scope=scope)
        if method not in self._methods or IDEMPOTENCY_HEADER not in headers:
            await self._app(scope, receive, send)
            return

        path = str(scope.get("path", "/"))
        valid_key = validate_idempotency_key(headers[IDEMPOTENCY_HEADER])
        if valid_key is None:
            resp = _problem_response(
                422,
                "validation-error",
                "Validation error",
                path,
                "One or more fields are invalid.",
                errors=[
                    {
                        "field": IDEMPOTENCY_HEADER,
                        "message": "must be 1..255 printable ASCII characters",
                    }
                ],
            )
            await resp(scope, receive, send)
            return

        raw_body = await self._read_body(receive)
        payload_hash = compute_payload_hash(raw_body)
        tenant_id, actor_id = self._scope_resolver(Request(scope))
        storage_key = build_storage_key(
            tenant_id=tenant_id,
            actor_id=actor_id,
            method=method,
            path=path,
            idempotency_key=valid_key,
        )

        result = await self._store.acquire(storage_key, payload_hash, self._lock_ttl_seconds)
        if result.outcome is AcquireOutcome.PAYLOAD_MISMATCH:
            resp = _problem_response(
                422,
                "idempotency-payload-mismatch",
                "Idempotency-Key already used with a different request payload",
                path,
                "Generate a new Idempotency-Key when changing request parameters.",
            )
            await resp(scope, receive, send)
            return

        if result.outcome is AcquireOutcome.IN_PROGRESS:
            resp = _problem_response(
                409,
                "idempotency-in-progress",
                "Request with this Idempotency-Key is currently in progress",
                path,
                "Retry after the original request completes.",
                headers={"Retry-After": "1"},
            )
            await resp(scope, receive, send)
            return

        if result.outcome is AcquireOutcome.REPLAY and result.response is not None:
            replay_headers = dict(result.response.headers)
            replay_headers[REPLAYED_HEADER] = "true"
            replay = Response(
                content=result.response.body,
                status_code=result.response.status_code,
                headers=replay_headers,
            )
            await replay(scope, receive, send)
            return

        await self._execute_and_record(
            scope=scope,
            raw_body=raw_body,
            send=send,
            storage_key=storage_key,
            payload_hash=payload_hash,
        )

    async def _read_body(self, receive: Receive) -> bytes:
        chunks: list[bytes] = []
        while True:
            message = await receive()
            if message["type"] == "http.request":
                body_chunk = message.get("body", b"")
                if body_chunk:
                    chunks.append(body_chunk)
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                break
        return b"".join(chunks)

    async def _execute_and_record(
        self,
        *,
        scope: Scope,
        raw_body: bytes,
        send: Send,
        storage_key: str,
        payload_hash: str,
    ) -> None:
        body_sent = False

        async def replay_receive() -> Message:
            nonlocal body_sent
            if not body_sent:
                body_sent = True
                return {"type": "http.request", "body": raw_body, "more_body": False}
            return {"type": "http.disconnect"}

        status_code = 500
        captured_headers: dict[str, str] = {}
        start_message: Message | None = None
        response_chunks: list[bytes] = []

        async def capture_send(message: Message) -> None:
            nonlocal status_code, start_message
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                mutable = MutableHeaders(raw=message["headers"])
                if 200 <= status_code < 300:
                    mutable[REPLAYED_HEADER] = "false"
                for header_name, header_val in mutable.items():
                    if header_name.lower() in _REPLAYABLE_HEADERS:
                        captured_headers[header_name] = header_val
                start_message = message
                return

            if message["type"] == "http.response.body":
                chunk = message.get("body", b"")
                if chunk:
                    response_chunks.append(chunk)
                if not message.get("more_body", False):
                    full_body = b"".join(response_chunks)
                    if 200 <= status_code < 300:
                        await self._store.complete(
                            storage_key,
                            payload_hash,
                            StoredResponse(status_code, captured_headers, full_body),
                            self._ttl_seconds,
                        )
                    else:
                        await self._store.release(storage_key)
                    if start_message is not None:
                        await send(start_message)
                    await send(
                        {"type": "http.response.body", "body": full_body, "more_body": False}
                    )

        try:
            await self._app(scope, replay_receive, capture_send)
        except Exception:
            await self._store.release(storage_key)
            raise
