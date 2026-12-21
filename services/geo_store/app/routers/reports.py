from fastapi import APIRouter, Depends, Response, status
import redis.asyncio as redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.rate_limiter import (
    enforce_report_rate_limit,
    release_daily_discovery_slot,
    reserve_daily_discovery_slot,
)
from app.redis_client import get_redis, invalidate_tenant_geo_cache
from app.schemas import WasteReportCreate, WasteReportOut

router = APIRouter(prefix="/api/v1/waste-reports", tags=["Waste Reports"])


@router.post("", response_model=WasteReportOut, status_code=status.HTTP_201_CREATED)
async def submit_waste_report(
    payload: WasteReportCreate,
    response: Response,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> WasteReportOut:
    # 1. Offline sync idempotency check (retried syncs should NOT burn rate limit quota)
    if payload.client_report_id is not None:
        existing_sql = text("""
            SELECT id, tenant_id, location_id, client_report_id,
                   ST_Y(location) AS latitude, ST_X(location) AS longitude,
                   accuracy_m, location_source, amount_bucket, waste_type,
                   description, photo_url, status, reporter_id, reporter_role,
                   observed_at, created_at
            FROM locations.waste_reports
            WHERE tenant_id = :tenant_id AND client_report_id = :client_report_id
        """)
        existing = (
            await db.execute(
                existing_sql,
                {
                    "tenant_id": str(payload.tenant_id),
                    "client_report_id": str(payload.client_report_id),
                },
            )
        ).mappings().first()
        if existing:
            return WasteReportOut(**dict(existing), discovered_new_location=False)

    # 2. Enforce per-user sliding-window report submission rate limit
    rl_headers = await enforce_report_rate_limit(
        r=r,
        tenant_id=str(payload.tenant_id),
        reporter_id=payload.reporter_id,
        reporter_role=payload.reporter_role,
    )
    for k, v in rl_headers.items():
        response.headers[k] = v

    # 3. Check if a registered location already exists within PROXIMITY_MATCH_METERS (8m)
    probe_sql = text("""
        SELECT id FROM locations.locations
        WHERE tenant_id = :tenant_id
          AND status = 'ACTIVE'
          AND ST_DWithin(
              location::geography,
              ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
              :radius_m
          )
        LIMIT 1
    """)
    nearby = (
        await db.execute(
            probe_sql,
            {
                "tenant_id": str(payload.tenant_id),
                "lon": payload.longitude,
                "lat": payload.latitude,
                "radius_m": settings.proximity_match_meters,
            },
        )
    ).first()
    discovered_new = nearby is None

    # 4. If this report will discover a new location, reserve a daily discovery slot (max 2/day)
    reserved_discovery_key: str | None = None
    if discovered_new:
        reserved_discovery_key, disc_headers = await reserve_daily_discovery_slot(
            r=r,
            tenant_id=str(payload.tenant_id),
            reporter_id=payload.reporter_id,
            reporter_role=payload.reporter_role,
        )
        for k, v in disc_headers.items():
            response.headers[k] = v

    # 5. Insert into PostGIS (triggers assign_location & location_from_report execute atomically)
    try:
        insert_sql = text("""
            INSERT INTO locations.waste_reports (
                tenant_id, client_report_id, location, accuracy_m, location_source,
                amount_bucket, waste_type, description, photo_url,
                reporter_id, reporter_role, observed_at
            ) VALUES (
                :tenant_id, :client_report_id,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                :accuracy_m, :location_source,
                :amount_bucket, :waste_type, :description, :photo_url,
                :reporter_id, :reporter_role, :observed_at
            )
            RETURNING id
        """)
        new_id = (
            await db.execute(
                insert_sql,
                {
                    "tenant_id": str(payload.tenant_id),
                    "client_report_id": str(payload.client_report_id)
                    if payload.client_report_id
                    else None,
                    "lon": payload.longitude,
                    "lat": payload.latitude,
                    "accuracy_m": payload.accuracy_m,
                    "location_source": payload.location_source,
                    "amount_bucket": payload.amount_bucket.value,
                    "waste_type": payload.waste_type,
                    "description": payload.description,
                    "photo_url": payload.photo_url,
                    "reporter_id": payload.reporter_id,
                    "reporter_role": payload.reporter_role,
                    "observed_at": payload.observed_at,
                },
            )
        ).scalar_one()
        await db.commit()
    except Exception:
        await db.rollback()
        await release_daily_discovery_slot(r, reserved_discovery_key)
        raise

    await invalidate_tenant_geo_cache(r, str(payload.tenant_id))

    fetch_sql = text("""
        SELECT id, tenant_id, location_id, client_report_id,
               ST_Y(location) AS latitude, ST_X(location) AS longitude,
               accuracy_m, location_source, amount_bucket, waste_type,
               description, photo_url, status, reporter_id, reporter_role,
               observed_at, created_at
        FROM locations.waste_reports
        WHERE id = :id
    """)
    row = (await db.execute(fetch_sql, {"id": str(new_id)})).mappings().one()
    return WasteReportOut(**dict(row), discovered_new_location=discovered_new)