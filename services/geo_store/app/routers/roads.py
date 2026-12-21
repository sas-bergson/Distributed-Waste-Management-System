import json
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
import redis.asyncio as redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.redis_client import cache_get_json, cache_set_json, get_redis, invalidate_tenant_geo_cache
from app.schemas import RoadSegmentCreate, RoadSegmentOut

router = APIRouter(prefix="/api/v1/road-segments", tags=["Road Segments"])


@router.get("", response_model=dict[str, Any])
async def list_road_segments(
    tenant_id: UUID,
    bbox: str | None = Query(default=None, description="min_lon,min_lat,max_lon,max_lat"),
    condition: str | None = None,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict[str, Any]:
    cache_key = f"geo:{tenant_id}:roads:{bbox}:{condition}"
    cached = await cache_get_json(r, cache_key)
    if cached is not None:
        return cached

    filters = ["tenant_id = :tenant_id"]
    params: dict[str, Any] = {"tenant_id": str(tenant_id)}

    if bbox:
        parts = [float(x) for x in bbox.split(",")]
        if len(parts) != 4:
            raise HTTPException(status_code=422, detail="bbox must be min_lon,min_lat,max_lon,max_lat")
        min_lon, min_lat, max_lon, max_lat = parts
        filters.append("ST_Intersects(geometry, ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326))")
        params.update(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)

    if condition:
        filters.append("condition = :condition")
        params["condition"] = condition

    sql = text(f"""
        SELECT id, tenant_id, ST_AsGeoJSON(geometry)::json AS geometry,
               road_name, condition, reported_by, reporter_role, last_reported_at
        FROM locations.road_segments
        WHERE {" AND ".join(filters)}
        LIMIT 2000
    """)
    rows = (await db.execute(sql, params)).mappings().all()

    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": str(row["id"]),
                "geometry": row["geometry"],
                "properties": {
                    "id": str(row["id"]),
                    "road_name": row["road_name"],
                    "condition": row["condition"],
                    "last_reported_at": row["last_reported_at"].isoformat(),
                },
            }
            for row in rows
        ],
    }
    await cache_set_json(r, cache_key, fc)
    return fc


@router.post("", response_model=RoadSegmentOut, status_code=status.HTTP_201_CREATED)
async def create_road_segment(
    payload: RoadSegmentCreate,
    db: AsyncSession = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> RoadSegmentOut:
    geojson_line = json.dumps({"type": "LineString", "coordinates": payload.coordinates})
    sql = text("""
        INSERT INTO locations.road_segments (
            tenant_id, geometry, road_name, condition, reported_by, reporter_role
        ) VALUES (
            :tenant_id, ST_SetSRID(ST_GeomFromGeoJSON(:geojson), 4326),
            :road_name, :condition, :reported_by, :reporter_role
        )
        RETURNING id, tenant_id, ST_AsGeoJSON(geometry)::json AS geometry,
                  road_name, condition, reported_by, reporter_role, last_reported_at
    """)
    row = (
        await db.execute(
            sql,
            {
                "tenant_id": str(payload.tenant_id),
                "geojson": geojson_line,
                "road_name": payload.road_name,
                "condition": payload.condition.value,
                "reported_by": payload.reported_by,
                "reporter_role": payload.reporter_role,
            },
        )
    ).mappings().one()
    await db.commit()
    await invalidate_tenant_geo_cache(r, str(payload.tenant_id))
    return RoadSegmentOut(**dict(row))