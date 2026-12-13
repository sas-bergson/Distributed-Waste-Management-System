"""GiST-backed PostGIS spatial query builders for locations and viewport consumers."""

from __future__ import annotations

from sqlalchemy import Select, func, select

from locations_db.models import RoadSegment, SRID_WGS84, WasteLocation


def select_waste_locations_in_bbox(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
    tenant_id: str = "default",
    limit: int = 2000,
) -> Select[tuple[WasteLocation, str]]:
    """Build a GiST-indexed viewport query returning WasteLocation rows + GeoJSON geometry."""
    envelope = func.ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, SRID_WGS84)
    return (
        select(WasteLocation, func.ST_AsGeoJSON(WasteLocation.geom).label("geojson"))
        .where(
            WasteLocation.tenant_id == tenant_id,
            func.ST_Intersects(WasteLocation.geom, envelope),
        )
        .limit(limit)
    )


def select_waste_locations_within_meters(
    longitude: float,
    latitude: float,
    radius_meters: float,
    tenant_id: str = "default",
    limit: int = 100,
) -> Select[tuple[WasteLocation]]:
    """Build a GiST-indexed proximity query using geography ST_DWithin."""
    point_geog = func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), SRID_WGS84).cast(
        type_=None
    )
    return (
        select(WasteLocation)
        .where(
            WasteLocation.tenant_id == tenant_id,
            func.ST_DWithin(
                func.geography(WasteLocation.geom),
                func.geography(point_geog),
                radius_meters,
            ),
        )
        .limit(limit)
    )


def select_road_segments_in_bbox(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
    tenant_id: str = "default",
    limit: int = 2000,
) -> Select[tuple[RoadSegment, str]]:
    """Build a GiST-indexed viewport query returning RoadSegment rows + GeoJSON geometry."""
    envelope = func.ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, SRID_WGS84)
    return (
        select(RoadSegment, func.ST_AsGeoJSON(RoadSegment.geom).label("geojson"))
        .where(
            RoadSegment.tenant_id == tenant_id,
            func.ST_Intersects(RoadSegment.geom, envelope),
        )
        .limit(limit)
    )
