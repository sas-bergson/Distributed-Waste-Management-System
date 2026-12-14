"""Domain enumerations for the DWMS locations PostGIS schema."""

from enum import StrEnum


class AmountBucket(StrEnum):
    """Coarse classification of waste volume (matches README palette spec)."""

    EMPTY = "empty"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    OVERFLOW = "overflow"
    UNKNOWN = "unknown"


class RoadCondition(StrEnum):
    """Accessibility of the road serving a waste location (matches README Dimension B)."""

    GOOD = "good"
    DEGRADED = "degraded"
    UNPAVED = "unpaved"
    IMPASSABLE = "impassable"


class WasteType(StrEnum):
    """Primary waste stream category."""

    ORGANIC = "organic"
    PLASTIC = "plastic"
    METAL = "metal"
    GLASS = "glass"
    MIXED = "mixed"
    HAZARDOUS = "hazardous"
    CONSTRUCTION = "construction"
    ELECTRONIC = "electronic"
    OTHER = "other"


class LocationSource(StrEnum):
    """Origin of the waste report."""

    CITIZEN = "citizen"
    FIELD_AGENT = "field_agent"
    IOT_BIN = "iot_bin"


class ReportStatus(StrEnum):
    """Lifecycle status of a location report."""

    ACTIVE = "active"
    STALE = "stale"
    RESOLVED = "resolved"
    REJECTED = "rejected"
