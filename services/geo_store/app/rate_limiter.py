from datetime import UTC, datetime, timedelta
import time
import uuid

from fastapi import HTTPException, status
import redis.asyncio as redis

from app.config import settings

# Roles exempt from citizen spam throttling
EXEMPT_ROLES = {"ADMIN", "IOT_SENSOR"}

# Atomic Sliding-Window Rate Limiter (ZSET)
# KEYS[1] = sorted set key
# ARGV[1] = now_ms, ARGV[2] = window_ms, ARGV[3] = max_requests, ARGV[4] = unique_member
SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local count = redis.call('ZCARD', key)

if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = 1
    if oldest[2] then
        retry_after = math.max(1, math.ceil((tonumber(oldest[2]) + window - now) / 1000))
    end
    return {0, 0, retry_after}
end

redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window)
return {1, limit - count - 1, 0}
"""

# Atomic Daily Quota Reservation (INCR + TTL until midnight UTC)
# KEYS[1] = daily counter key
# ARGV[1] = max_daily_discoveries, ARGV[2] = ttl_seconds
DAILY_DISCOVERY_LUA = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

local current = tonumber(redis.call('GET', key) or '0')
if current >= limit then
    local remaining_ttl = redis.call('TTL', key)
    if remaining_ttl < 1 then remaining_ttl = ttl end
    return {0, 0, remaining_ttl}
end

local new_val = redis.call('INCR', key)
if new_val == 1 then
    redis.call('EXPIRE', key, ttl)
end
return {1, limit - new_val, 0}
"""


def _seconds_until_midnight_utc(now: datetime) -> int:
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, int((tomorrow - now).total_seconds()))


async def enforce_report_rate_limit(
    r: redis.Redis,
    tenant_id: str,
    reporter_id: str,
    reporter_role: str,
) -> dict[str, str]:
    """Enforces sliding-window report submission limits per user."""
    if reporter_role.upper() in EXEMPT_ROLES:
        return {}

    key = f"rl:reports:{tenant_id}:{reporter_id}"
    now_ms = int(time.time() * 1000)
    window_ms = settings.rate_limit_reports_window_seconds * 1000
    member = f"{now_ms}:{uuid.uuid4().hex[:8]}"

    allowed, remaining, retry_after = await r.eval(
        SLIDING_WINDOW_LUA,
        1,
        key,
        now_ms,
        window_ms,
        settings.rate_limit_reports_max,
        member,
    )

    if not int(allowed):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Report rate limit exceeded ({settings.rate_limit_reports_max} reports per "
                f"{settings.rate_limit_reports_window_seconds}s). Retry in {retry_after}s."
            ),
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(settings.rate_limit_reports_max),
                "X-RateLimit-Remaining": "0",
            },
        )

    return {
        "X-RateLimit-Limit": str(settings.rate_limit_reports_max),
        "X-RateLimit-Remaining": str(remaining),
    }


async def reserve_daily_discovery_slot(
    r: redis.Redis,
    tenant_id: str,
    reporter_id: str,
    reporter_role: str,
) -> tuple[str | None, dict[str, str]]:
    """
    Atomically reserves 1 daily location-discovery slot (max 2/day per user).
    Returns (redis_key_if_reserved, rate_limit_headers).
    """
    if reporter_role.upper() in EXEMPT_ROLES:
        return None, {}

    now = datetime.now(UTC)
    day_bucket = now.strftime("%Y-%m-%d")
    key = f"rl:discovery:{tenant_id}:{reporter_id}:{day_bucket}"
    ttl = _seconds_until_midnight_utc(now)

    allowed, remaining, retry_after = await r.eval(
        DAILY_DISCOVERY_LUA,
        1,
        key,
        settings.rate_limit_daily_discoveries_max,
        ttl,
    )

    if not int(allowed):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Daily location discovery limit reached (max "
                f"{settings.rate_limit_daily_discoveries_max} new locations per UTC day). "
                f"You can still submit reports to existing locations."
            ),
            headers={
                "Retry-After": str(retry_after),
                "X-Discovery-Limit": str(settings.rate_limit_daily_discoveries_max),
                "X-Discovery-Remaining": "0",
            },
        )

    return key, {
        "X-Discovery-Limit": str(settings.rate_limit_daily_discoveries_max),
        "X-Discovery-Remaining": str(remaining),
    }


async def release_daily_discovery_slot(r: redis.Redis, key: str | None) -> None:
    """Refunds a reserved discovery slot if DB insertion fails or matches an existing location."""
    if not key:
        return
    val = await r.decr(key)
    if val <= 0:
        await r.delete(key)