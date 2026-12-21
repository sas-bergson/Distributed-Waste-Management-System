from fastapi import APIRouter, Depends, HTTPException, status
import redis.asyncio as redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.redis_client import get_redis

router = APIRouter(tags=["Health"])


@router.get("/healthz")
async def healthz(
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict[str, str]:
    try:
        await db.execute(text("SELECT 1"))
        await r.ping()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Dependency check failed: {exc}",
        ) from exc
    return {"status": "ok", "postgis": "up", "redis": "up"}