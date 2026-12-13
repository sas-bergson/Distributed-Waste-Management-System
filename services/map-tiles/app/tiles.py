"""Tile math and MVT encoding for Feature 28."""

from __future__ import annotations

import gzip
import hashlib

import mercantile
import mapbox_vector_tile

EXTENT = 4096
BUFFER = 64
MAX_ZOOM = 22

VALID_LAYERS = {"waste", "roads"}


class TileError(ValueError):
    def __init__(self, param, detail):
        super().__init__(detail)
        self.param = param
        self.detail = detail


def validate_tile(z, x, y):
    if isinstance(z, bool) or not isinstance(z, int):
        raise TileError("z", "z must be an integer")
    if z < 0 or z > MAX_ZOOM:
        raise TileError("z", "z must be between 0 and %d" % MAX_ZOOM)
    limit = 1 << z
    if isinstance(x, bool) or not isinstance(x, int) or x < 0 or x >= limit:
        raise TileError("x", "x must be between 0 and %d for z=%d" % (limit - 1, z))
    if isinstance(y, bool) or not isinstance(y, int) or y < 0 or y >= limit:
        raise TileError("y", "y must be between 0 and %d for z=%d" % (limit - 1, z))


def validate_layers(layers):
    if not layers:
        return ["waste", "roads"]
    out = [s.strip() for s in layers.split(",") if s.strip()]
    if not out:
        return ["waste", "roads"]
    for layer in out:
        if layer not in VALID_LAYERS:
            raise TileError("layers", "unknown layer %r" % layer)
    seen = set()
    uniq = []
    for layer in out:
        if layer not in seen:
            seen.add(layer)
            uniq.append(layer)
    return uniq


def tile_bounds(z, x, y):
    b = mercantile.bounds(x, y, z)
    return b.west, b.south, b.east, b.north


def _point_px(lon, lat, west, south, east, north):
    """Project lon/lat onto the tile's 4096 grid.

    Coordinates are deliberately not clamped: a feature kept by the 64-pixel
    buffer sits outside [0, EXTENT], and clamping would pin it to the tile edge.
    """
    if east == west:
        px = 0
    else:
        px = (lon - west) / (east - west) * EXTENT
    if north == south:
        py = 0
    else:
        py = (north - lat) / (north - south) * EXTENT
    return int(round(px)), int(round(py))


def buffer_degrees(z, x, y):
    """The 64-pixel tile buffer (D4) converted to map degrees for this tile."""
    west, south, east, north = tile_bounds(z, x, y)
    return (east - west) * BUFFER / EXTENT, (north - south) * BUFFER / EXTENT


def _in_bounds(lon, lat, west, south, east, north, buffer=BUFFER):
    pad_lon = (east - west) * buffer / EXTENT
    pad_lat = (north - south) * buffer / EXTENT
    return (west - pad_lon <= lon <= east + pad_lon) and (
        south - pad_lat <= lat <= north + pad_lat
    )


def _bbox_intersect(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def build_tile(store, tenant_id, z, x, y, layers):
    west, south, east, north = tile_bounds(z, x, y)
    pad_lon, pad_lat = buffer_degrees(z, x, y)
    waste_features = []
    road_features = []

    if "waste" in layers:
        for w in store.waste_for(tenant_id):
            if not _in_bounds(w.lon, w.lat, west, south, east, north):
                continue
            px, py = _point_px(w.lon, w.lat, west, south, east, north)
            waste_features.append({
                "geometry": {"type": "Point", "coordinates": [px, py]},
                "properties": {
                    "waste_id": w.waste_id,
                    "amount_bucket": w.amount_bucket,
                    "road_condition": w.road_condition,
                    "waste_type": w.waste_type,
                    "reported_at": w.reported_at,
                    "stale": bool(w.stale),
                    "request_state": w.request_state,
                },
            })

    if "roads" in layers:
        for r in store.roads_for(tenant_id):
            lons = [c[0] for c in r.coords]
            lats = [c[1] for c in r.coords]
            rbbox = (min(lons), min(lats), max(lons), max(lats))
            tbbox = (west - pad_lon, south - pad_lat, east + pad_lon, north + pad_lat)
            if not _bbox_intersect(rbbox, tbbox):
                continue
            tcoords = []
            for lon, lat in r.coords:
                tcoords.append(_point_px(lon, lat, west, south, east, north))
            road_features.append({
                "geometry": {"type": "LineString", "coordinates": tcoords},
                "properties": {
                    "road_id": r.road_id,
                    "road_condition": r.road_condition,
                    "name": r.name,
                },
            })

    layers_list = []
    if "waste" in layers:
        layers_list.append({"name": "waste", "features": waste_features})
    if "roads" in layers:
        layers_list.append({"name": "roads", "features": road_features})

    empty = (len(waste_features) == 0 and len(road_features) == 0)
    return layers_list, empty


def encode_tile(layers_list):
    return mapbox_vector_tile.encode(layers_list, default_options={"extents": EXTENT})


def content_etag(tile_bytes):
    h = hashlib.sha256(tile_bytes).hexdigest()[:16]
    return '"%s"' % h


def empty_etag(z, x, y, tenant_id, layers):
    """Validator for an empty tile, scoped to the tenant and the requested layers.

    An empty tile for tenant A says nothing about tenant B, and a roads-only
    request says nothing about a request for both layers, so both belong in the
    hash. Reusing one validator across those cases answers 304 with the wrong
    meaning.
    """
    key = "empty:%d:%d:%d:%s:%s" % (z, x, y, tenant_id, ",".join(layers))
    h = hashlib.sha256(key.encode()).hexdigest()[:16]
    return '"%s"' % h


def gzip_bytes(data):
    return gzip.compress(data, compresslevel=6)
