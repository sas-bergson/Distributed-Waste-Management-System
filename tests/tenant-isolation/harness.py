"""Plain-ASGI client for the isolation suite: no HTTP server, no extra dependency."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: Any

    def without_request_id(self) -> Any:
        """The body with the per-request id blanked, to compare two error bodies (G7)."""
        if isinstance(self.body, dict) and "error" in self.body:
            return {"error": {**self.body["error"], "request_id": "-"}}
        return self.body


def _raw_headers(token: str | None, headers) -> list[tuple[bytes, bytes]]:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or [])]
    if token:
        raw.append((b"authorization", f"Bearer {token}".encode()))
    return raw


async def request(app, method: str, path: str, *, token: str | None = None, headers=(),
                  body: Any = None, query: str = "") -> Response:
    payload = b"" if body is None else json.dumps(body).encode()
    scope = {"type": "http", "method": method, "path": path, "query_string": query.encode(),
             "headers": _raw_headers(token, headers)}
    sent: list[dict] = []
    delivered = False

    async def receive():
        nonlocal delivered
        if delivered:
            await asyncio.sleep(3600)
        delivered = True
        return {"type": "http.request", "body": payload, "more_body": False}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    raw = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    hdrs = {k.decode().lower(): v.decode() for k, v in start["headers"]}
    return Response(start["status"], hdrs, json.loads(raw) if raw else None)


class Subscription:
    """An open WebSocket subscription. `messages` collects what the server pushed."""

    def __init__(self, app, path: str, *, token: str | None, query: str = "", headers=()) -> None:
        self.messages: list[dict] = []
        self.accepted = False
        self.close_code: int | None = None
        self._inbox: asyncio.Queue = asyncio.Queue()
        self._inbox.put_nowait({"type": "websocket.connect"})
        scope = {"type": "websocket", "path": path, "query_string": query.encode(),
                 "headers": _raw_headers(token, headers)}
        self._task = asyncio.ensure_future(app(scope, self._inbox.get, self._send))

    async def _send(self, message):
        if message["type"] == "websocket.accept":
            self.accepted = True
        elif message["type"] == "websocket.close":
            self.close_code = message.get("code")
        elif message["type"] == "websocket.send":
            self.messages.append(json.loads(message["text"]))

    async def settle(self) -> None:
        for _ in range(5):
            await asyncio.sleep(0)

    async def close(self) -> None:
        self._inbox.put_nowait({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(self._task, timeout=2)
