from types import SimpleNamespace

import jwt
import pytest
from fastapi.testclient import TestClient

from app import main


JWT_SECRET = "test-only-secret"
client = TestClient(main.app)


@pytest.fixture(autouse=True)
def configure_jwt(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")


def token(claims):
    return jwt.encode(claims, JWT_SECRET, algorithm="HS256")


def test_healthz_is_available_without_authentication():
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_tile_route_requires_a_bearer_token():
    response = client.get("/v1/api/tiles/0/0/0.mvt")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_tile_route_rejects_invalid_token():
    response = client.get(
        "/v1/api/tiles/0/0/0.mvt",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_tile_route_requires_tenant_id_claim():
    response = client.get(
        "/v1/api/tiles/0/0/0.mvt",
        headers={"Authorization": f"Bearer {token({})}"},
    )

    assert response.status_code == 403


def test_authenticated_tile_uses_private_authorization_aware_cache(monkeypatch):
    encoded_layers = {}

    def encode(layers):
        encoded_layers["layers"] = layers
        return b"encoded-tile"

    monkeypatch.setattr(
        main,
        "mapbox_vector_tile",
        SimpleNamespace(encode=encode),
    )
    response = client.get(
        "/v1/api/tiles/0/0/0.mvt",
        headers={"Authorization": f"Bearer {token({'tenant_id': 'tenant-1'})}"},
    )

    assert response.status_code == 200
    assert response.content == b"encoded-tile"
    assert response.headers["cache-control"] == "private, max-age=60"
    assert response.headers["vary"] == "Authorization"
    properties = encoded_layers["layers"][0]["features"][0]["properties"]
    assert properties["fill_pct"] == 85
    assert "amount" not in properties


@pytest.mark.parametrize(
    ("z", "x", "y"),
    [(-1, 0, 0), (23, 0, 0), (1, 2, 0), (1, 0, 2), (0, -1, 0)],
)
def test_tile_route_rejects_invalid_coordinates(z, x, y):
    response = client.get(
        f"/v1/api/tiles/{z}/{x}/{y}.mvt",
        headers={"Authorization": f"Bearer {token({'tenant_id': 'tenant-1'})}"},
    )

    assert response.status_code == 400
