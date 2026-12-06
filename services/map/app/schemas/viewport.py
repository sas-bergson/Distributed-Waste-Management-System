import math
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field


class ViewportValidationError(ValueError):
    """The bounding box cannot be queried."""


@dataclass(frozen=True, slots=True)
class Bounds:
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float


def validate_bounds(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
) -> Bounds:
    """Reject missing order, non-finite values, and ranges outside WGS84."""
    values = {
        "min_lon": min_lon,
        "min_lat": min_lat,
        "max_lon": max_lon,
        "max_lat": max_lat,
    }
    for name, value in values.items():
        if not math.isfinite(value):
            raise ViewportValidationError(f"{name} must be a finite number")

    if not -180 <= min_lon <= 180 or not -180 <= max_lon <= 180:
        raise ViewportValidationError("longitude must be between -180 and 180")
    if not -90 <= min_lat <= 90 or not -90 <= max_lat <= 90:
        raise ViewportValidationError("latitude must be between -90 and 90")
    if min_lon >= max_lon or min_lat >= max_lat:
        raise ViewportValidationError("min_lon and min_lat must be strictly less than max")

    return Bounds(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)


class PointGeometry(BaseModel):
    type: Literal["Point"]
    coordinates: list[float] = Field(min_length=2, max_length=2)


class WasteProperties(BaseModel):
    id: str
    amount_bucket: str
    waste_type: str
    road_condition: str
    reported_at: str


class WasteFeature(BaseModel):
    type: Literal["Feature"]
    geometry: PointGeometry
    properties: WasteProperties


class FeatureCollection(BaseModel):
    type: Literal["FeatureCollection"]
    features: list[WasteFeature]
