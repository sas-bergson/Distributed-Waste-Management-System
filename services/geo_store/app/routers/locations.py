from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
import redis.asyncio as redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import Location
from app.redis_client import cache_get_json, cache_set_json, get_redis, invalidate_tenant_geo_cache
from app.schemas import LocationOut, LocationUpdate

router = APIRouter(prefix="/api/v1/locations", tags=["Locations"])


def _is_stale(last_reported_at: datetime) -> bool:
    cutoff = datetime.now(UTC) - timedelta(days=settings.stale_threshold_days)
    ts = last_reported_at if last_reported_at.tzinfo else last_reported_at.replace(tzinfo=UTC)
    return ts < cutoff


@router.get("", response_model=dict[str, Any])
async def search_locations(
    tenant_id: UUID,
    bbox: str | None = Query(default=None, description="min_lon,min_lat,max_lon,max_lat"),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_m: float = Query(default=500.0, gt=0, le=50000),
    amount_bucket: str | None = None,
    waste_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict[str, Any]:
    cache_key = f"geo:{tenant_id}:locs:{bbox}:{lat}:{lon}:{radius_m}:{amount_bucket}:{waste_type}"
    cached = await cache_get_json(r, cache_key)
    if cached is not None:
        return cached

    filters = ["tenant_id = :tenant_id", "status = 'ACTIVE'"]
    params: dict[str, Any] = {"tenant_id": str(tenant_id)}

    if bbox:
        parts = [float(x) for x in bbox.split(",")]
        if len(parts) != 4:
            raise HTTPException(status_code=422, detail="bbox must be min_lon,min_lat,max_lon,max_lat")
        min_lon, min_lat, max_lon, max_lat = parts
        filters.append("location && ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)")
        params.update(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)
    elif lat is not None and lon is not None:
        filters.append(
            "ST_DWithin(location::geography, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :radius_m)"
        )
        params.update(lon=lon, lat=lat, radius_m=radius_m)

    if amount_bucket:
        filters.append("current_amount_bucket = :amount_bucket")
        params["amount_bucket"] = amount_bucket
    if waste_type:
        filters.append("primary_waste_type = :waste_type")
        params["waste_type"] = waste_type

    where_sql = " AND ".join(filters)
    sql = text(f"""
        SELECT id, tenant_id, ST_Y(location) AS lat, ST_X(location) AS lon,
               display_name, description, status, current_amount_bucket,
               primary_waste_type, last_reported_at, reporter_id, reporter_role,
               created_at, updated_at
        FROM locations.locations
        WHERE {where_sql}
        ORDER BY last_reported_at DESC
        LIMIT 1000
    """)
    rows = (await db.execute(sql, params)).mappings().all()

    features = []
    for row in rows:
        stale = _is_stale(row["last_reported_at"])
        features.append({
            "type": "Feature",
            "id": str(row["id"]),
            "geometry": {"type": "Point", "coordinates": [row["lon"], row["lat"]]},
            "properties": {
                "id": str(row["id"]),
                "tenant_id": str(row["tenant_id"]),
                "display_name": row["display_name"],
                "description": row["description"],
                "status": row["status"],
                "current_amount_bucket": "UNKNOWN" if stale else row["current_amount_bucket"],
                "raw_amount_bucket": row["current_amount_bucket"],
                "primary_waste_type": row["primary_waste_type"],
                "is_stale": stale,
                "last_reported_at": row["last_reported_at"].isoformat(),
            },
        })

    fc = {"type": "FeatureCollection", "features": features}
    await cache_set_json(r, cache_key, fc)
    return fc


@router.get("/{location_id}", response_model=LocationOut)
async def get_location(
    location_id: UUID,
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> LocationOut:
    cache_key = f"geo:{tenant_id}:loc:{location_id}"
    cached = await cache_get_json(r, cache_key)
    if cached is not None:
        return LocationOut(**cached)

    sql = text("""
        SELECT id, tenant_id, ST_Y(location) AS latitude, ST_X(location) AS longitude,
               display_name, description, status, current_amount_bucket,
               primary_waste_type, last_reported_at, reporter_id, reporter_role,
               created_at, updated_at
        FROM locations.locations
        WHERE id = :id AND tenant_id = :tenant_id
    """)
    row = (await db.execute(sql, {"id": str(location_id), "tenant_id": str(tenant_id)})).mappings().first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")

    out = LocationOut(**dict(row), is_stale=_is_stale(row["last_reported_at"]))
    await cache_set_json(r, cache_key, out.model_dump())
    return out


@router.patch("/{location_id}", response_model=LocationOut)
async def update_location(
    location_id: UUID,
    tenant_id: UUID,
    payload: LocationUpdate,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> LocationOut:
    loc = await db.get(Location, location_id)
    if not loc or loc.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")

    if payload.display_name is not None:
        loc.display_name = payload.display_name
    if payload.description is not None:
        loc.description = payload.description
    if payload.status is not None:
        loc.status = payload.status.value

    await db.commit()
    await invalidate_tenant_geo_cache(r, str(tenant_id))
    return await get_location(location_id=location_id, tenant_id=tenant_id, db=db, r=r)


@router.get("/{location_id}/reports", response_model=list[dict[str, Any]])
async def list_location_reports(
    location_id: UUID,
    tenant_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    sql = text("""
        SELECT id, tenant_id, location_id, client_report_id,
               ST_Y(location) AS latitude, ST_X(location) AS longitude,
               accuracy_m, location_source, amount_bucket, waste_type,
               description, photo_url, status, reporter_id, reporter_role,
               observed_at, created_at, version
        FROM locations.waste_reports
        WHERE tenant_id = :tenant_id AND location_id = :location_id
        ORDER BY observed_at DESC
        LIMIT :limit OFFSET :offset
    """)
    rows = (
        await db.execute(
            sql,
            {
                "tenant_id": str(tenant_id),
                "location_id": str(location_id),
                "limit": limit,
                "offset": offset,
            },
        )
    ).mappings().all()
    return [dict(row) for row in rows]