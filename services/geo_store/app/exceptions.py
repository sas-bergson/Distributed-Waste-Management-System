import logging
from typing import Any
import uuid

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

logger = logging.getLogger("dwms.geo_store.exceptions")


# ---------------------------------------------------------------------------
# 1. Domain Exception Hierarchy
# ---------------------------------------------------------------------------
class GeoStoreError(Exception):
    """Base exception for all expected domain and application errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "GEO_STORE_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class ResourceNotFoundError(GeoStoreError):
    def __init__(self, resource: str, identifier: Any) -> None:
        super().__init__(
            message=f"{resource} '{identifier}' was not found.",
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class VersionConflictError(GeoStoreError):
    def __init__(self, expected: int, actual: int) -> None:
        super().__init__(
            message=f"Optimistic lock conflict: expected version {expected}, current is {actual}.",
            code="VERSION_CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details={"expected_version": expected, "current_version": actual},
        )


class InvalidStateTransitionError(GeoStoreError):
    def __init__(self, current_state: str, target_state: str) -> None:
        super().__init__(
            message=f"Invalid state transition from '{current_state}' to '{target_state}'.",
            code="INVALID_STATE_TRANSITION",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={"from_state": current_state, "to_state": target_state},
        )


# ---------------------------------------------------------------------------
# 2. Request ID / Distributed Tracing Middleware
# ---------------------------------------------------------------------------
class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attaches a correlation ID to request.state and response headers for tracing."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response


# ---------------------------------------------------------------------------
# 3. Standard Error Response Builder
# ---------------------------------------------------------------------------
def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    req_id = getattr(request.state, "request_id", None)
    body: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "request_id": req_id,
            "path": request.url.path,
        }
    }
    if details is not None:
        body["error"]["details"] = details

    merged_headers = dict(headers or {})
    if req_id:
        merged_headers.setdefault("X-Request-ID", req_id)

    return JSONResponse(status_code=status_code, content=body, headers=merged_headers)


# ---------------------------------------------------------------------------
# 4. Registration Entrypoint
# ---------------------------------------------------------------------------
def register_exception_handlers(app: FastAPI) -> None:
    """Binds all global exception handlers and tracing middleware to the FastAPI app."""
    app.add_middleware(RequestIDMiddleware)

    @app.exception_handler(GeoStoreError)
    async def handle_geo_store_error(request: Request, exc: GeoStoreError) -> JSONResponse:
        return _error_response(
            request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            422: "UNPROCESSABLE_ENTITY",
            429: "RATE_LIMIT_EXCEEDED",
            503: "SERVICE_UNAVAILABLE",
        }
        return _error_response(
            request,
            status_code=exc.status_code,
            code=code_map.get(exc.status_code, f"HTTP_{exc.status_code}"),
            message=str(exc.detail),
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", [])),
                "message": err.get("msg"),
                "type": err.get("type"),
            }
            for err in exc.errors()
        ]
        return _error_response(
            request,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            message="Request payload or query parameters failed validation.",
            details=sanitized_errors,
        )

    @app.exception_handler(IntegrityError)
    async def handle_db_integrity_error(
        request: Request, exc: IntegrityError
    ) -> JSONResponse:
        logger.warning("Database integrity violation on %s: %s", request.url.path, exc.orig)
        return _error_response(
            request,
            status_code=status.HTTP_409_CONFLICT,
            code="DATABASE_INTEGRITY_CONFLICT",
            message="Operation conflicts with an existing record or database constraint.",
        )

    @app.exception_handler(OperationalError)
    async def handle_db_operational_error(
        request: Request, exc: OperationalError
    ) -> JSONResponse:
        logger.error("PostgreSQL/PostGIS unavailable on %s: %s", request.url.path, exc)
        return _error_response(
            request,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_UNAVAILABLE",
            message="Spatial database is temporarily unavailable. Please retry shortly.",
        )

    @app.exception_handler(DBAPIError)
    async def handle_dbapi_error(request: Request, exc: DBAPIError) -> JSONResponse:
        # Catches PostGIS geometry parse errors (e.g., invalid WKT/GeoJSON coordinates)
        logger.warning("DBAPI/PostGIS error on %s: %s", request.url.path, exc.orig)
        return _error_response(
            request,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="SPATIAL_QUERY_ERROR",
            message="Invalid spatial geometry or database parameter.",
        )

    @app.exception_handler(RedisError)
    async def handle_redis_error(request: Request, exc: RedisError) -> JSONResponse:
        logger.error("Redis cache/rate-limiter error on %s: %s", request.url.path, exc)
        return _error_response(
            request,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="CACHE_STORE_UNAVAILABLE",
            message="Cache and rate-limiting backend is temporarily unavailable.",
        )

    @app.exception_handler(Exception)
    async def handle_unhandled_exception(
        request: Request, exc: Exception
    ) -> JSONResponse:
        # Full traceback logged internally; generic message returned to client
        logger.exception(
            "Unhandled internal error [request_id=%s] on %s %s",
            getattr(request.state, "request_id", "unknown"),
            request.method,
            request.url.path,
        )
        return _error_response(
            request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred.",
        )