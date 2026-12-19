"""Request ids for the DWMS error envelope and the X-Request-Id header.

The contract (rule G2) says the gateway generates a ULID when the request has no
`X-Request-Id`. A ULID is 26 Crockford base32 characters: 48 bits of milliseconds
since the epoch, then 80 random bits. It sorts by time, which helps when reading logs.
The gateway (shared/tenancy/ts) uses the same format.
"""

from __future__ import annotations

import os
import re
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ULID_PATTERN = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$")


def new_ulid(now_ms: int | None = None) -> str:
    ms = int(time.time() * 1000) if now_ms is None else now_ms
    if not 0 <= ms < 2**48:
        raise ValueError("timestamp out of ULID range")
    value = (ms << 80) | int.from_bytes(os.urandom(10), "big")
    chars = []
    for _ in range(26):
        chars.append(_ALPHABET[value & 31])
        value >>= 5
    return "".join(reversed(chars))
