import gzip

import mapbox_vector_tile

from app.store import RoadSegment, Store, WasteLocation
from app.tiles import (
    BUFFER,
    EXTENT,
    _in_bounds,
    build_tile,
    tile_bounds,
)

TOKEN_A = "token-a"
TOKEN_B = "token-b"
BASE_TILE = (14, 8531, 6123)


def auth(t):
    return {"Authorization": "Bearer " + t}


def test_T01_contract_headers(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.mapbox-vector-tile")
    assert r.headers.get("content-encoding") == "gzip"
    assert "etag" in r.headers
    assert "cache-control" in r.headers


def test_T02_decoding(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    assert r.status_code == 200
    raw = r.content
    dec = mapbox_vector_tile.decode(raw)
    assert "waste" in dec and "roads" in dec
    assert dec["waste"]["extent"] == 4096
    assert len(dec["waste"]["features"]) >= 1


def test_T03_attribute_contract(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    raw = r.content
    dec = mapbox_vector_tile.decode(raw)
    allowed_buckets = {"empty", "low", "moderate", "high", "overflow", "unknown"}
    states = {"none", "requested", "assigned", "in_progress", "collected", "rejected", "cancelled"}
    conds = {"good", "degraded", "unpaved", "impassable"}
    for f in dec["waste"]["features"]:
        p = f["properties"]
        assert p["amount_bucket"] in allowed_buckets
        assert isinstance(p["stale"], bool)
        assert isinstance(p["reported_at"], int)
        assert p["road_condition"] in conds
        assert p["request_state"] in states
        assert set(p.keys()) <= {"waste_id", "amount_bucket", "road_condition", "waste_type", "reported_at", "stale", "request_state"}
    # no colour / tenant keys
    for f in dec["waste"]["features"] + dec["roads"]["features"]:
        for k in f["properties"]:
            assert "color" not in k and "colour" not in k and "tenant" not in k


def test_T04_empty_tile(client):
    # a tile far from seeded data
    r = client.get("/tiles/14/0/0.mvt", headers=auth(TOKEN_A))
    assert r.status_code == 204
    assert r.content == b""
    assert "cache-control" in r.headers


def test_T05_bounds(client):
    for path in ("/tiles/23/0/0.mvt", "/tiles/14/999999/0.mvt"):
        r = client.get(path, headers=auth(TOKEN_A))
        assert r.status_code == 400
        assert r.headers["content-type"].startswith("application/problem+json")
        assert "param" in r.json()


def test_T06_conditional(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    etag = r.headers["etag"]
    r2 = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers={**auth(TOKEN_A), "If-None-Match": etag})
    assert r2.status_code == 304
    assert r2.headers["etag"] == etag


def test_T07_isolation(client):
    z, x, y = BASE_TILE
    ra = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    rb = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_B))
    assert ra.status_code == 200 and rb.status_code == 200
    assert len(ra.content) != len(rb.content)


def test_T08_auth(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y))
    assert r.status_code == 401
    assert "www-authenticate" in {k.lower() for k in r.headers.keys()}


def test_T09_overzoom(client):
    # z=20 tile containing the seeded point
    r = client.get("/tiles/20/546015/391903.mvt", headers=auth(TOKEN_A))
    assert r.status_code == 200
    raw = r.content
    dec = mapbox_vector_tile.decode(raw)
    assert "waste" in dec
    assert len(dec["waste"]["features"]) >= 1


def test_T10_layers_filter(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt?layers=roads" % (z, x, y), headers=auth(TOKEN_A))
    assert r.status_code == 200
    raw = r.content
    dec = mapbox_vector_tile.decode(raw)
    assert "roads" in dec
    assert "waste" not in dec


def test_T13_tiles_are_private_and_vary_on_authorization(client):
    z, x, y = BASE_TILE
    r = client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    cache = r.headers["cache-control"].lower()
    assert "private" in cache
    assert "public" not in cache
    assert "no-transform" in cache
    assert r.headers["vary"].lower() == "authorization"

    etag = r.headers["etag"]
    r304 = client.get(
        "/tiles/%d/%d/%d.mvt" % (z, x, y),
        headers={**auth(TOKEN_A), "If-None-Match": etag},
    )
    assert r304.status_code == 304
    assert "private" in r304.headers["cache-control"].lower()

    empty = client.get("/tiles/14/0/0.mvt", headers=auth(TOKEN_A))
    assert empty.status_code == 204
    assert "private" in empty.headers["cache-control"].lower()
    assert empty.headers["vary"].lower() == "authorization"


def test_T14_empty_etag_depends_on_tenant_and_layers(client):
    tenant_a = client.get("/tiles/14/0/0.mvt", headers=auth(TOKEN_A))
    tenant_b = client.get("/tiles/14/0/0.mvt", headers=auth(TOKEN_B))
    roads_only = client.get("/tiles/14/0/0.mvt?layers=roads", headers=auth(TOKEN_A))

    tags = {
        tenant_a.headers["etag"],
        tenant_b.headers["etag"],
        roads_only.headers["etag"],
    }
    assert len(tags) == 3

    # A validator from one context must not answer 304 in another.
    crossed = client.get(
        "/tiles/14/0/0.mvt",
        headers={**auth(TOKEN_B), "If-None-Match": tenant_a.headers["etag"]},
    )
    assert crossed.status_code == 204
    assert crossed.headers["etag"] != tenant_a.headers["etag"]


def test_T15_buffer_is_64_extent_pixels(client):
    z, x, y = BASE_TILE
    west, south, east, north = tile_bounds(z, x, y)
    pad_lon = (east - west) * BUFFER / EXTENT
    pad_lat = (north - south) * BUFFER / EXTENT
    mid_lat = (south + north) / 2
    mid_lon = (west + east) / 2

    assert _in_bounds(east + pad_lon * 0.9, mid_lat, west, south, east, north)
    assert _in_bounds(west - pad_lon * 0.9, mid_lat, west, south, east, north)
    assert _in_bounds(mid_lon, north + pad_lat * 0.9, west, south, east, north)
    assert _in_bounds(mid_lon, south - pad_lat * 0.9, west, south, east, north)
    assert not _in_bounds(east + pad_lon * 1.1, mid_lat, west, south, east, north)
    assert not _in_bounds(mid_lon, south - pad_lat * 1.1, west, south, east, north)


def test_T16_buffered_features_are_kept_and_projected_outside_the_extent():
    z, x, y = BASE_TILE
    west, south, east, north = tile_bounds(z, x, y)
    pad_lon, pad_lat = (
        (east - west) * BUFFER / EXTENT,
        (north - south) * BUFFER / EXTENT,
    )
    mid_lat = (south + north) / 2
    inside_id, outside_id = 901, 902

    def at(waste_id, lon):
        return WasteLocation(
            waste_id, "tenant-a", lon, mid_lat, "low", "good", "plastic", 0, False, "none"
        )

    seam_road = RoadSegment(
        903,
        "tenant-a",
        [(west + (east - west) * 0.4, mid_lat), (east + (east - west) * 0.4, mid_lat)],
        "good",
        "Edge road",
    )
    store = Store(
        waste=[at(inside_id, east + pad_lon * 0.5), at(outside_id, east + pad_lon * 2.0)],
        roads=[seam_road],
    )

    layers, empty = build_tile(store, "tenant-a", z, x, y, ["waste", "roads"])
    assert not empty
    waste_ids = [f["properties"]["waste_id"] for f in layers[0]["features"]]
    assert waste_ids == [inside_id]
    kept = layers[0]["features"][0]["geometry"]["coordinates"][0]
    assert kept > EXTENT - 1

    road = layers[1]["features"][0]
    assert road["properties"]["road_id"] == 903


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200


def test_metrics(client):
    z, x, y = BASE_TILE
    client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "tile_request" in r.text
