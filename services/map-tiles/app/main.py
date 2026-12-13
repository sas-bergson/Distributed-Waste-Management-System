import os
from importlib import import_module

import jwt
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError

try:
    mapbox_vector_tile = import_module("mapbox_vector_tile")
except ModuleNotFoundError:
    mapbox_vector_tile = None

app = FastAPI(
    title="DWMS Map Tiles Service",
    description="Serves tenant-authenticated Mapbox Vector Tiles (MVT) for Feature 28",
    version="0.1.0",
)

bearer_scheme = HTTPBearer(auto_error=False)


def require_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="A bearer access token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="JWT_SECRET is not configured")

    algorithm = os.getenv("JWT_ALGORITHM", "HS256")
    try:
        claims = jwt.decode(credentials.credentials, secret, algorithms=[algorithm])
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="The bearer access token is invalid or expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    tenant_id = claims.get("tenant_id")
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise HTTPException(status_code=403, detail="The access token has no tenant_id")

    return tenant_id


@app.get("/")
def root():
    return {"service": "map-tiles", "feature": 28, "status": "running"}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/v1/api/tiles/{z}/{x}/{y}.mvt")
def get_mvt_tile(
    z: int,
    x: int,
    y: int,
    _tenant_id: str = Depends(require_tenant),
):
    if z < 0 or z > 22 or x < 0 or y < 0 or x >= 2**z or y >= 2**z:
        raise HTTPException(status_code=400, detail="Invalid tile coordinates")

    if mapbox_vector_tile is None:
        raise HTTPException(
            status_code=503,
            detail="Map tile encoding dependency is unavailable",
        )

    # Temporary fake data (replace with tenant-filtered Feature 24 / PostGIS data).
    tile_data = [
        {
            "name": "waste",
            "features": [
                {
                    "geometry": {
                        "type": "Point",
                        "coordinates": [0.5, 0.5],
                    },
                    "properties": {
                        "id": 1,
                        "fill_pct": 85,
                        "road_condition": "good",
                    },
                }
            ],
        }
    ]

    mvt = mapbox_vector_tile.encode(tile_data)
    return Response(
        content=mvt,
        media_type="application/vnd.mapbox-vector-tile",
        headers={
            "Cache-Control": "private, max-age=60",
            "Vary": "Authorization",
        },
    )
