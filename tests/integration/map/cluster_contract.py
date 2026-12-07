"""Clustering contract for Feature 27 (map service, Objective 2).

This module is the single place where the TEST suite states what it expects
from the clustering implementation (`feat/obj2/cluster`). If the IMP branch
settles on different names or thresholds, change them HERE and the tests follow.

Assumed Python API (in ``services/map/app/clustering.py``)::

    cluster_viewport(points, bbox, zoom) -> GeoJSON FeatureCollection (dict)

* ``points``: iterable of GeoJSON Point Features, each with a unique ``id``
  and a ``properties`` dict (e.g. ``amount_bucket``, ``road_condition``).
* ``bbox``: ``(min_lon, min_lat, max_lon, max_lat)``, RFC 7946 axis order.
* ``zoom``: integer web-map zoom level in ``[MIN_ZOOM, MAX_ZOOM]``.

Assumed HTTP API (Feature 24 viewport endpoint, extended by Feature 27)::

    GET {VIEWPORT_PATH}?min_lon=<float>&min_lat=<float>&max_lon=<float>&max_lat=<float>&zoom=<int>

The bounding box is sent as four separate query parameters, not a single
``bbox`` string. Use :func:`viewport_params` to build them.
"""

from __future__ import annotations

from typing import Any

MIN_ZOOM = 0
MAX_ZOOM = 22
# Highest zoom at which points may still be grouped. Above it every point is
# returned individually ("cluster expansion").
CLUSTER_MAX_ZOOM = 16
# A cluster must represent at least this many points.
CLUSTER_MIN_POINTS = 2

VIEWPORT_PATH = "/v1/viewport"
DEFAULT_IMPL = "app.clustering:cluster_viewport"


def viewport_params(
    bbox: tuple[float, float, float, float], zoom: int | str
) -> dict[str, Any]:
    """Query params for ``GET {VIEWPORT_PATH}`` from an RFC 7946 bbox and zoom."""
    min_lon, min_lat, max_lon, max_lat = bbox
    return {
        "min_lon": min_lon,
        "min_lat": min_lat,
        "max_lon": max_lon,
        "max_lat": max_lat,
        "zoom": zoom,
    }


def is_cluster(feature: dict[str, Any]) -> bool:
    return bool(feature["properties"].get("cluster", False))


def represented_points(feature: dict[str, Any]) -> int:
    """How many input points a returned feature stands for."""
    return int(feature["properties"]["point_count"]) if is_cluster(feature) else 1


def assert_valid_response(fc: dict[str, Any], zoom: int) -> None:
    """Validate the GeoJSON shape every clustering response must have."""
    assert fc["type"] == "FeatureCollection"
    assert isinstance(fc["features"], list)
    for feature in fc["features"]:
        assert feature["type"] == "Feature"
        geometry = feature["geometry"]
        assert geometry["type"] == "Point"
        lon, lat = geometry["coordinates"]
        assert -180.0 <= lon <= 180.0
        assert -90.0 <= lat <= 90.0
        props = feature["properties"]
        assert isinstance(props.get("cluster", False), bool)
        if is_cluster(feature):
            assert zoom <= CLUSTER_MAX_ZOOM, (
                "no clusters allowed above CLUSTER_MAX_ZOOM"
            )
            assert props["cluster_id"] is not None
            assert isinstance(props["point_count"], int)
            assert props["point_count"] >= CLUSTER_MIN_POINTS
            assert isinstance(props["expansion_zoom"], int)
            assert zoom < props["expansion_zoom"] <= CLUSTER_MAX_ZOOM + 1
        else:
            assert feature.get("id") is not None, "individual markers keep their id"
