import logging

from fastapi import FastAPI

from app.exceptions import register_exception_handlers
from app.routers import health, locations, reports, requests, roads

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

app = FastAPI(
    title="DWMS Geo Store & Request Data Service",
    version="0.1.0",
    description="PostGIS + Redis Data Service for DWMS (Feature 21)",
)

# Register global correlation ID middleware & safe exception handlers
register_exception_handlers(app)

app.include_router(health.router)
app.include_router(locations.router)
app.include_router(reports.router)
app.include_router(roads.router)
app.include_router(requests.router)