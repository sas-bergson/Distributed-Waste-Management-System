"""Fixtures for the Feature 27 clustering & zoom suite.

Environment variables:
    DWMS_CLUSTER_IMPL          "module:function" of the implementation under test
                               (default: app.clustering:cluster_viewport, imported
                               with services/map on sys.path).
    DWMS_REQUIRE_CLUSTER_IMPL  set to 1 to FAIL instead of skip when the
                               implementation cannot be imported (use in CI once
                               feat/obj2/cluster is merged).
"""

from __future__ import annotations

import importlib
import os
import random
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import reference_clustering
from cluster_contract import DEFAULT_IMPL

REPO_ROOT = Path(__file__).resolve().parents[3]
MAP_SERVICE_DIR = REPO_ROOT / "services" / "map"

ClusterFn = Callable[..., dict[str, Any]]

# Synthetic data only (CONTRIBUTING → Data Privacy Rules): coordinates sit inside
# the simulator's default SIM_BBOX (0.0,0.0 → 0.1,0.1).
SIM_BBOX = (0.0, 0.0, 0.1, 0.1)
WORLD_BBOX = (-180.0, -85.0, 180.0, 85.0)
DISTRICT_A = (0.02, 0.02)
DISTRICT_B = (0.08, 0.08)


def _load_service_impl() -> ClusterFn:
    target = os.environ.get("DWMS_CLUSTER_IMPL", DEFAULT_IMPL)
    module_name, _, func_name = target.partition(":")
    if str(MAP_SERVICE_DIR) not in sys.path:
        sys.path.insert(0, str(MAP_SERVICE_DIR))
    try:
        module = importlib.import_module(module_name)
        fn: ClusterFn = getattr(module, func_name)
    except (ImportError, AttributeError) as exc:
        reason = f"clustering implementation {target!r} not available yet ({exc})"
        if os.environ.get("DWMS_REQUIRE_CLUSTER_IMPL") == "1":
            pytest.fail(reason)
        pytest.skip(reason)
    return fn


@pytest.fixture(params=["reference", "service"])
def cluster(request: pytest.FixtureRequest) -> ClusterFn:
    """The clustering function under test.

    ``reference`` validates the tests against the contract oracle;
    ``service`` is the real map-service implementation (skipped until merged).
    """
    if request.param == "reference":
        return reference_clustering.cluster_viewport
    return _load_service_impl()


def make_point(pid: str, lon: float, lat: float, **props: Any) -> dict[str, Any]:
    properties = {"amount_bucket": "moderate", "road_condition": "good", **props}
    return {
        "type": "Feature",
        "id": pid,
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": properties,
    }


def scatter(
    prefix: str, center: tuple[float, float], count: int, spread: float, seed: int
) -> list[dict[str, Any]]:
    """Deterministic cloud of ``count`` points within ±spread degrees of center."""
    rng = random.Random(seed)
    return [
        make_point(
            f"{prefix}-{i}",
            center[0] + rng.uniform(-spread, spread),
            center[1] + rng.uniform(-spread, spread),
        )
        for i in range(count)
    ]


@pytest.fixture
def dense_district() -> list[dict[str, Any]]:
    """300 reports packed within ~110 m — a dense market/landfill area."""
    return scatter("a", DISTRICT_A, 300, 0.001, seed=27)


@pytest.fixture
def two_districts(dense_district: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Two dense districts ~9 km apart."""
    return dense_district + scatter("b", DISTRICT_B, 200, 0.001, seed=72)


@pytest.fixture
def mixed_city(two_districts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Two dense districts plus 40 sparse reports across the simulator bbox."""
    rng = random.Random(2727)
    sparse = [
        make_point(f"s-{i}", rng.uniform(0.0, 0.1), rng.uniform(0.0, 0.1))
        for i in range(40)
    ]
    return two_districts + sparse
