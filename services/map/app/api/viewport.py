from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from app.schemas.viewport import FeatureCollection, ViewportValidationError, validate_bounds
from app.services.viewport import ViewportService, ViewportStoreError

router = APIRouter()


def _service(request: Request) -> ViewportService:
    cache = request.app.state.cache
    reader = request.app.state.reader
    if cache is None or reader is None:
        raise HTTPException(status_code=503, detail="viewport store unavailable")
    return ViewportService(
        cache=cache,
        reader=reader,
        max_features=request.app.state.settings.map_max_features_per_query,
    )


@router.get("/v1/viewport")
async def get_viewport(
    request: Request,
    min_lon: float = Query(...),
    min_lat: float = Query(...),
    max_lon: float = Query(...),
    max_lat: float = Query(...),
    zoom: int | None = Query(default=None, ge=0, le=22),
) -> JSONResponse:
    try:
        bounds = validate_bounds(min_lon, min_lat, max_lon, max_lat)
    except ViewportValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        result = await _service(request).load(bounds, zoom)
    except ViewportStoreError as exc:
        raise HTTPException(status_code=503, detail="viewport store unavailable") from exc

    collection = FeatureCollection.model_validate(result.collection)
    ttl = request.app.state.settings.map_cache_ttl_seconds
    if result.cache_status == "BYPASS":
        cache_control = "no-store"
    else:
        cache_control = f"public, max-age={ttl}"

    return JSONResponse(
        content=collection.model_dump(),
        media_type="application/geo+json",
        headers={
            "X-Cache": result.cache_status,
            "X-Truncated": "true" if result.truncated else "false",
            "Cache-Control": cache_control,
        },
    )
