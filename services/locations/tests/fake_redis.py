"""In-process async Redis double for the idempotency tests.

It implements SET NX EX, GET, DELETE and the three Lua scripts the store ships with. The scripts
are mirrored in Python (matched by identity), so these tests check the store's logic; the
`test_idempotency_redis_live.py` suite runs the real Lua against a real Redis when one is available.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from app import idempotency


class FakeAsyncRedis:
    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self.data: dict[str, str] = {}
        self.ttls: dict[str, int | None] = {}
        self._expires: dict[str, float] = {}
        self._clock = clock or (lambda: 0.0)

    def _purge(self, name: str) -> None:
        deadline = self._expires.get(name)
        if deadline is not None and deadline <= self._clock():
            self.data.pop(name, None)
            self.ttls.pop(name, None)
            self._expires.pop(name, None)

    def _store(self, name: str, value: str, ex: int | None) -> None:
        self.data[name] = value
        self.ttls[name] = ex
        if ex is None:
            self._expires.pop(name, None)
        else:
            self._expires[name] = self._clock() + ex

    async def set(
        self, name: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> bool | None:
        self._purge(name)
        if nx and name in self.data:
            return None
        self._store(name, value, ex)
        return True

    async def get(self, name: str) -> str | None:
        self._purge(name)
        return self.data.get(name)

    async def delete(self, *names: str) -> int:
        removed = 0
        for key in names:
            self._purge(key)
            if key in self.data:
                del self.data[key]
                self.ttls.pop(key, None)
                self._expires.pop(key, None)
                removed += 1
        return removed

    def _owned_record(self, name: str, token: str) -> bool:
        self._purge(name)
        raw = self.data.get(name)
        if raw is None:
            return False
        try:
            rec = json.loads(raw)
        except ValueError:
            return False
        if not isinstance(rec, dict):
            return False
        return rec.get("state") == "in_progress" and rec.get("token") == token

    async def eval(self, script: str, numkeys: int, *keys_and_args: str | int) -> int:
        name = str(keys_and_args[0])
        args = keys_and_args[numkeys:]
        if script is idempotency._LUA_COMPLETE:
            token, value, ttl = str(args[0]), str(args[1]), int(args[2])
            self._purge(name)
            if name not in self.data:
                self._store(name, value, ttl)
                return 1
            if self._owned_record(name, token):
                self._store(name, value, ttl)
                return 1
            return 0
        if script is idempotency._LUA_RELEASE:
            if self._owned_record(name, str(args[0])):
                await self.delete(name)
                return 1
            return 0
        if script is idempotency._LUA_EXTEND:
            if self._owned_record(name, str(args[0])):
                ttl = int(args[1])
                self.ttls[name] = ttl
                self._expires[name] = self._clock() + ttl
                return 1
            return 0
        raise AssertionError("FakeAsyncRedis only knows the idempotency scripts")
