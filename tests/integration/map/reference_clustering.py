"""Reference clustering oracle — TEST CODE ONLY, not the production algorithm.

The suite runs every contract test against this oracle as well as the real
implementation. That proves the tests themselves are consistent with the
contract before ``feat/obj2/cluster`` lands, so a failure against the real
service points at the service rather than at the test.

Algorithm: nested Web-Mercator grid. At zoom ``z`` the world is split into
``2**(z + 3)`` cells per axis (~64 px cells on 512 px tiles); every cell holding
at least CLUSTER_MIN_POINTS points becomes one cluster. Cells nest across
zooms, so clusters only ever split as zoom increases.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from cluster_contract import CLUSTER_MAX_ZOOM, CLUSTER_MIN_POINTS, MAX_ZOOM, MIN_ZOOM

_MAX_LAT = 85.05112878  # Web Mercator limit


def _mercator(lon: float, lat: float) -> tuple[float, float]:
    lat = max(-_MAX_LAT, min(_MAX_LAT, lat))
    x = (lon + 180.0) / 360.0
    s = math.sin(math.radians(lat))
    y = 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)
    return min(x, 1 - 1e-12), min(max(y, 0.0), 1 - 1e-12)


def _cell(point: dict[str, Any], zoom: int) -> tuple[int, int]:
    x, y = _mercator(*point["geometry"]["coordinates"])
    n = 2 ** (zoom + 3)
    return int(x * n), int(y * n)


def _expansion_zoom(members: list[dict[str, Any]], zoom: int) -> int:
    for z in range(zoom + 1, CLUSTER_MAX_ZOOM + 1):
        if len({_cell(p, z) for p in members}) > 1:
            return z
    return CLUSTER_MAX_ZOOM + 1


def cluster_viewport(
    points: Iterable[dict[str, Any]],
    bbox: tuple[float, float, float, float],
    zoom: int,
) -> dict[str, Any]:
    if isinstance(zoom, bool) or not isinstance(zoom, int):
        raise TypeError("zoom must be an integer")
    if not MIN_ZOOM <= zoom <= MAX_ZOOM:
        raise ValueError(f"zoom must be in [{MIN_ZOOM}, {MAX_ZOOM}]")
    min_lon, min_lat, max_lon, max_lat = bbox
    if min_lon > max_lon or min_lat > max_lat:
        raise ValueError("bbox must be (min_lon, min_lat, max_lon, max_lat)")

    inside = [
        p
        for p in points
        if min_lon <= p["geometry"]["coordinates"][0] <= max_lon
        and min_lat <= p["geometry"]["coordinates"][1] <= max_lat
    ]
    inside.sort(key=lambda p: str(p["id"]))  # order-independent output

    if zoom > CLUSTER_MAX_ZOOM:
        groups: dict[Any, list[dict[str, Any]]] = {p["id"]: [p] for p in inside}
    else:
        groups = defaultdict(list)
        for p in inside:
            groups[_cell(p, zoom)].append(p)

    features: list[dict[str, Any]] = []
    for key, members in sorted(groups.items(), key=lambda kv: str(kv[0])):
        if zoom > CLUSTER_MAX_ZOOM or len(members) < CLUSTER_MIN_POINTS:
            features.extend(
                {
                    "type": "Feature",
                    "id": p["id"],
                    "geometry": p["geometry"],
                    "properties": {**p["properties"], "cluster": False},
                }
                for p in members
            )
            continue
        lon = sum(p["geometry"]["coordinates"][0] for p in members) / len(members)
        lat = sum(p["geometry"]["coordinates"][1] for p in members) / len(members)
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "cluster": True,
                    "cluster_id": f"{zoom}/{key[0]}/{key[1]}",
                    "point_count": len(members),
                    "expansion_zoom": _expansion_zoom(members, zoom),
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}
