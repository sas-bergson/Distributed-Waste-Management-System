import gzip
import mapbox_vector_tile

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


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200


def test_metrics(client):
    z, x, y = BASE_TILE
    client.get("/tiles/%d/%d/%d.mvt" % (z, x, y), headers=auth(TOKEN_A))
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "tile_request" in r.text
