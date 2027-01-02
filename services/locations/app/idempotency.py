"""Multi-tenant Idempotency-Key store and ASGI middleware (Objective 1, Feature 20)."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import logging
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol
from urllib.parse import parse_qsl, quote, urlencode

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

logger = logging.getLogger(__name__)

# Lua scripts keep the "is this lock still mine?" check and the write in one atomic step on
# the Redis server. Without them a slow request whose lock already expired could overwrite or
# delete the record of the request that legitimately took over the key.
_LUA_COMPLETE = """
local raw = redis.call('GET', KEYS[1])
if not raw then
  return redis.call('SET', KEYS[1], ARGV[2], 'NX', 'EX', ARGV[3]) and 1 or 0
end
local ok, rec = pcall(cjson.decode, raw)
if ok and type(rec) == 'table' and rec.state == 'in_progress' and rec.token == ARGV[1] then
  redis.call('SET', KEYS[1], ARGV[2], 'EX', ARGV[3])
  return 1
end
return 0
"""
_LUA_RELEASE = """
local raw = redis.call('GET', KEYS[1])
if not raw then return 0 end
local ok, rec = pcall(cjson.decode, raw)
if ok and type(rec) == 'table' and rec.state == 'in_progress' and rec.token == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""
_LUA_EXTEND = """
local raw = redis.call('GET', KEYS[1])
if not raw then return 0 end
local ok, rec = pcall(cjson.decode, raw)
if ok and type(rec) == 'table' and rec.state == 'in_progress' and rec.token == ARGV[1] then
  return redis.call('EXPIRE', KEYS[1], ARGV[2])
end
return 0
"""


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
    # Ownership token handed to the request that won the lock (ACQUIRED only). It must be
    # passed back to complete/release/extend so a stale owner cannot touch a newer record.
    token: str | None = None


class IdempotencyStore(Protocol):
    async def acquire(
        self, storage_key: str, payload_hash: str, lock_ttl_seconds: int
    ) -> AcquireResult: ...

    async def complete(
        self,
        storage_key: str,
        payload_hash: str,
        response: StoredResponse,
        ttl_seconds: int,
        *,
        token: str,
    ) -> bool: ...

    async def release(self, storage_key: str, *, token: str) -> bool: ...

    async def extend(self, storage_key: str, lock_ttl_seconds: int, *, token: str) -> bool: ...


class AsyncRedisLike(Protocol):
    async def set(
        self, name: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> bool | None: ...

    async def get(self, name: str) -> str | bytes | None: ...

    async def delete(self, *names: str) -> int: ...

    async def eval(self, script: str, numkeys: int, *keys_and_args: str | int) -> int: ...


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


def normalize_query(raw_query: str) -> str:
    """Sort query parameters so `?a=1&b=2` and `?b=2&a=1` map to the same record."""
    pairs = parse_qsl(raw_query, keep_blank_values=True)
    return urlencode(sorted(pairs))


def build_storage_key(
    *,
    tenant_id: str,
    actor_id: str,
    method: str,
    path: str,
    idempotency_key: str,
    query: str = "",
) -> str:
    """Scope records by tenant, actor, method, path and query string.

    The query string is part of the scope because two requests to the same path with
    different parameters are different operations, even when the client reuses a key.

    Fields are joined with ":", so tenant, actor and path are percent-encoded first. Without
    that, tenant "a:b" with actor "c" and tenant "a" with actor "b:c" would build the same key
    and one tenant could replay the other's stored response.
    """
    key_digest = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
    normalized = normalize_query(query)
    query_part = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16] if normalized else "-"
    tenant, actor, safe_path = (quote(v, safe="") for v in (tenant_id, actor_id, path))
    return (
        f"dwms:idempotency:{tenant}:{actor}:{method.upper()}:{safe_path}:{query_part}:{key_digest}"
    )


def new_lock_token() -> str:
    return uuid.uuid4().hex


def _encode_record(
    *,
    state: str,
    payload_hash: str,
    token: str | None = None,
    response: StoredResponse | None = None,
) -> str:
    payload: dict[str, Any] = {"state": state, "payload_hash": payload_hash}
    if token is not None:
        payload["token"] = token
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
    token: str | None = None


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
                token = new_lock_token()
                self._entries[storage_key] = _MemoryEntry(
                    state="in_progress",
                    payload_hash=payload_hash,
                    expires_at=now + lock_ttl_seconds,
                    token=token,
                )
                return AcquireResult(AcquireOutcome.ACQUIRED, token=token)

            if existing.payload_hash != payload_hash:
                return AcquireResult(AcquireOutcome.PAYLOAD_MISMATCH)
            if existing.state == "in_progress" or existing.response is None:
                return AcquireResult(AcquireOutcome.IN_PROGRESS)
            return AcquireResult(AcquireOutcome.REPLAY, existing.response)

    def _owned(self, storage_key: str, token: str) -> _MemoryEntry | None:
        entry = self._entries.get(storage_key)
        if entry is None or entry.state != "in_progress" or entry.token != token:
            return None
        return entry

    async def complete(
        self,
        storage_key: str,
        payload_hash: str,
        response: StoredResponse,
        ttl_seconds: int,
        *,
        token: str,
    ) -> bool:
        async with self._lock:
            # Same rule as the Redis script: write if the key is free (our lock lapsed and
            # nobody took over) or if we still own it; never overwrite someone else's record.
            existing = self._entries.get(storage_key)
            if existing is not None and existing.expires_at <= self._clock():
                del self._entries[storage_key]
                existing = None
            if existing is not None and self._owned(storage_key, token) is None:
                return False
            self._entries[storage_key] = _MemoryEntry(
                state="completed",
                payload_hash=payload_hash,
                expires_at=self._clock() + ttl_seconds,
                response=response,
            )
            return True

    async def release(self, storage_key: str, *, token: str) -> bool:
        async with self._lock:
            if self._owned(storage_key, token) is None:
                return False
            del self._entries[storage_key]
            return True

    async def extend(self, storage_key: str, lock_ttl_seconds: int, *, token: str) -> bool:
        async with self._lock:
            entry = self._owned(storage_key, token)
            if entry is None or entry.expires_at <= self._clock():
                return False
            entry.expires_at = self._clock() + lock_ttl_seconds
            return True


class RedisIdempotencyStore:
    """Multi-replica Redis store using atomic SET NX EX locks (`Deploy = M`)."""

    def __init__(self, redis_client: AsyncRedisLike) -> None:
        self._redis = redis_client

    async def acquire(
        self, storage_key: str, payload_hash: str, lock_ttl_seconds: int
    ) -> AcquireResult:
        token = new_lock_token()
        pending = _encode_record(state="in_progress", payload_hash=payload_hash, token=token)
        for _ in range(3):
            acquired = await self._redis.set(storage_key, pending, nx=True, ex=lock_ttl_seconds)
            if acquired:
                return AcquireResult(AcquireOutcome.ACQUIRED, token=token)
            raw = await self._redis.get(storage_key)
            if raw is None:
                continue
            try:
                state, stored_hash, stored_response = _decode_record(raw)
            except (ValueError, KeyError, TypeError):
                # A record we cannot parse would otherwise turn every retry into a 500 until
                # the TTL runs out. Drop it and let this request take the lock.
                logger.warning("dropping unreadable idempotency record %s", storage_key)
                await self._redis.delete(storage_key)
                continue
            if stored_hash != payload_hash:
                return AcquireResult(AcquireOutcome.PAYLOAD_MISMATCH)
            if state == "in_progress" or stored_response is None:
                return AcquireResult(AcquireOutcome.IN_PROGRESS)
            return AcquireResult(AcquireOutcome.REPLAY, stored_response)
        return AcquireResult(AcquireOutcome.IN_PROGRESS)

    async def complete(
        self,
        storage_key: str,
        payload_hash: str,
        response: StoredResponse,
        ttl_seconds: int,
        *,
        token: str,
    ) -> bool:
        completed = _encode_record(state="completed", payload_hash=payload_hash, response=response)
        result = await self._redis.eval(
            _LUA_COMPLETE, 1, storage_key, token, completed, ttl_seconds
        )
        return bool(result)

    async def release(self, storage_key: str, *, token: str) -> bool:
        return bool(await self._redis.eval(_LUA_RELEASE, 1, storage_key, token))

    async def extend(self, storage_key: str, lock_ttl_seconds: int, *, token: str) -> bool:
        return bool(await self._redis.eval(_LUA_EXTEND, 1, storage_key, token, lock_ttl_seconds))


ANONYMOUS_ACTOR = "anonymous"


def default_jwt_scope_resolver(request: Request) -> tuple[str, str]:
    """Extract (tenant_id, sub) from verified request.state.user or JWT claims for key scoping."""
    user = getattr(request.state, "user", None)
    if user is not None:
        return str(getattr(user, "tenant_id", "default")), str(
            getattr(user, "sub", ANONYMOUS_ACTOR)
        )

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
                actor = str(claims.get("sub") or ANONYMOUS_ACTOR)
                return tenant, actor
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                pass
    return "default", ANONYMOUS_ACTOR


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
        lock_refresh_seconds: float | None = None,
        require_identity: bool = False,
    ) -> None:
        self._app = app
        # When True, a request whose caller cannot be identified is refused with 401 instead of
        # falling into the shared ("default", "anonymous") scope, where two unrelated clients
        # that pick the same key would replay each other's responses.
        self._require_identity = require_identity
        self._store = store
        self._ttl_seconds = ttl_seconds
        self._lock_ttl_seconds = lock_ttl_seconds
        # How often the in-flight lock is renewed while the handler runs. The default renews
        # three times per lock lifetime; 0 turns the heartbeat off (the old behaviour).
        self._lock_refresh_seconds = (
            lock_ttl_seconds / 3 if lock_refresh_seconds is None else lock_refresh_seconds
        )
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
        if self._require_identity and actor_id == ANONYMOUS_ACTOR:
            resp = _problem_response(
                401,
                "unauthorized",
                "Unauthorized",
                path,
                "Idempotent requests must identify the caller.",
            )
            await resp(scope, receive, send)
            return
        storage_key = build_storage_key(
            tenant_id=tenant_id,
            actor_id=actor_id,
            method=method,
            path=path,
            idempotency_key=valid_key,
            query=scope.get("query_string", b"").decode("latin-1"),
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

        if result.token is None:
            raise RuntimeError("idempotency store acquired a lock without an ownership token")
        await self._execute_and_record(
            scope=scope,
            raw_body=raw_body,
            send=send,
            storage_key=storage_key,
            payload_hash=payload_hash,
            token=result.token,
        )

    async def _keep_lock_alive(self, storage_key: str, token: str) -> None:
        """Renew the in-flight lock until cancelled, or until we notice we lost it."""
        while True:
            await asyncio.sleep(self._lock_refresh_seconds)
            try:
                still_ours = await self._store.extend(
                    storage_key, self._lock_ttl_seconds, token=token
                )
            except Exception:
                # A Redis hiccup must not kill the request; the next tick tries again.
                logger.warning("idempotency lock renewal failed for %s", storage_key)
                continue
            if not still_ours:
                logger.warning("idempotency lock lost before completion: %s", storage_key)
                return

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
        token: str,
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
                            token=token,
                        )
                    else:
                        await self._store.release(storage_key, token=token)
                    if start_message is not None:
                        await send(start_message)
                    await send(
                        {"type": "http.response.body", "body": full_body, "more_body": False}
                    )

        heartbeat: asyncio.Task[None] | None = None
        if self._lock_refresh_seconds > 0:
            heartbeat = asyncio.create_task(self._keep_lock_alive(storage_key, token))
        try:
            await self._app(scope, replay_receive, capture_send)
        except Exception:
            await self._store.release(storage_key, token=token)
            raise
        finally:
            if heartbeat is not None:
                heartbeat.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await heartbeat
