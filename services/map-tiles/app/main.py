"""FastAPI application for the map-tiles service (Feature 28)."""

from __future__ import annotations

import time
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

from .auth import tenant_from_authorization
from .store import STORE
from .tiles import (
    TileError,
    validate_tile,
    validate_layers,
    build_tile,
    encode_tile,
    content_etag,
    empty_etag,
    gzip_bytes,
)

app = FastAPI(title="map-tiles", version="0.1.0")

TILE_REQUESTS = Counter("tile_requests_total", "Tile requests by status", ["status"])
TILE_DURATION = Histogram("tile_request_duration_seconds", "Tile request duration in seconds")


def problem(status_code, title, detail, param=None):
    body = {"type": "about:blank", "title": title, "status": status_code, "detail": detail}
    if param:
        body["param"] = param
    return JSONResponse(status_code=status_code, content=body, media_type="application/problem+json")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/tiles/{z}/{x}/{y}.mvt")
def get_tile(z: int, x: int, y: int, request: Request, layers: str = None):
    start = time.perf_counter()
    try:
        try:
            validate_tile(z, x, y)
        except TileError as e:
            TILE_REQUESTS.labels(status="400").inc()
            return problem(400, "Invalid tile coordinates", e.detail, e.param)

        try:
            layer_list = validate_layers(layers)
        except TileError as e:
            TILE_REQUESTS.labels(status="400").inc()
            return problem(400, "Invalid layers parameter", e.detail, e.param)

        try:
            tenant_id = tenant_from_authorization(request.headers.get("authorization"))
        except HTTPException as he:
            TILE_REQUESTS.labels(status=str(he.status_code)).inc()
            resp = JSONResponse(
                status_code=he.status_code,
                content={"type": "about:blank", "title": "Unauthorized", "status": he.status_code, "detail": he.detail},
                media_type="application/problem+json",
            )
            if he.headers:
                for k, v in he.headers.items():
                    resp.headers[k] = v
            return resp

        layers_list, empty = build_tile(STORE, tenant_id, z, x, y, layer_list)

        if empty:
            etag = empty_etag(z, x, y)
            inm = request.headers.get("if-none-match")
            if inm and inm.strip() == etag:
                TILE_REQUESTS.labels(status="304").inc()
                return Response(status_code=304, headers={
                    "ETag": etag,
                    "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
                })
            TILE_REQUESTS.labels(status="204").inc()
            return Response(status_code=204, headers={
                "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
                "ETag": etag,
            })

        tile_bytes = encode_tile(layers_list)
        gz = gzip_bytes(tile_bytes)
        etag = content_etag(tile_bytes)

        inm = request.headers.get("if-none-match")
        if inm and inm.strip() == etag:
            TILE_REQUESTS.labels(status="304").inc()
            return Response(status_code=304, headers={
                "ETag": etag,
                "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
            })

        TILE_REQUESTS.labels(status="200").inc()
        return Response(
            content=gz,
            status_code=200,
            media_type="application/vnd.mapbox-vector-tile",
            headers={
                "Content-Encoding": "gzip",
                "ETag": etag,
                "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
                "Vary": "Cookie",
            },
        )
    finally:
        TILE_DURATION.observe(time.perf_counter() - start)
