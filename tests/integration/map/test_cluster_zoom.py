"""Feature 27 — clustering and zoom behaviour for dense map areas (Objective 2).

Every test runs twice through the ``cluster`` fixture: once against the
reference oracle and once against services/map (skipped until merged).
"""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

import pytest

from cluster_contract import (
    CLUSTER_MAX_ZOOM,
    MAX_ZOOM,
    MIN_ZOOM,
    assert_valid_response,
    is_cluster,
    represented_points,
)
from conftest import (
    DISTRICT_A,
    DISTRICT_B,
    SIM_BBOX,
    WORLD_BBOX,
    ClusterFn,
    make_point,
)

Points = list[dict[str, Any]]

LOW_ZOOMS = [0, 5, 10, 12]
CLUSTERING_ZOOMS = list(range(MIN_ZOOM, CLUSTER_MAX_ZOOM + 1))
EXPANDED_ZOOMS = list(range(CLUSTER_MAX_ZOOM + 1, MAX_ZOOM + 1))


def total_points(fc: dict[str, Any]) -> int:
    return sum(represented_points(f) for f in fc["features"])


# --- High-density grouping at low zoom ---------------------------------------


@pytest.mark.parametrize("zoom", LOW_ZOOMS)
def test_dense_district_collapses_into_few_clusters_at_low_zoom(
    cluster: ClusterFn, dense_district: Points, zoom: int
) -> None:
    fc = cluster(dense_district, SIM_BBOX, zoom)

    assert_valid_response(fc, zoom)
    # 300 markers within ~110 m must not reach the client one by one; a cluster
    # may straddle a grid/radius boundary, so allow a handful rather than exactly 1.
    assert len(fc["features"]) <= 4
    clustered = sum(represented_points(f) for f in fc["features"] if is_cluster(f))
    assert clustered >= 0.95 * len(dense_district)


def test_separate_districts_are_not_merged_at_city_zoom(
    cluster: ClusterFn, two_districts: Points
) -> None:
    zoom = 12  # ~9 km between districts is far more than one cluster radius here
    fc = cluster(two_districts, SIM_BBOX, zoom)

    assert_valid_response(fc, zoom)
    per_district: Counter[str] = Counter()
    for feature in fc["features"]:
        lon, lat = feature["geometry"]["coordinates"]
        near_a = abs(lon - DISTRICT_A[0]) + abs(lat - DISTRICT_A[1])
        near_b = abs(lon - DISTRICT_B[0]) + abs(lat - DISTRICT_B[1])
        assert min(near_a, near_b) < 0.01, "cluster drifted between districts"
        per_district["A" if near_a < near_b else "B"] += represented_points(feature)

    assert per_district == {"A": 300, "B": 200}


@pytest.mark.parametrize("zoom", CLUSTERING_ZOOMS)
def test_every_point_is_counted_exactly_once(
    cluster: ClusterFn, mixed_city: Points, zoom: int
) -> None:
    fc = cluster(mixed_city, WORLD_BBOX, zoom)

    assert_valid_response(fc, zoom)
    assert total_points(fc) == len(mixed_city)
    individual_ids = [f["id"] for f in fc["features"] if not is_cluster(f)]
    assert len(individual_ids) == len(set(individual_ids))


def test_cluster_centroid_lies_within_its_area(
    cluster: ClusterFn, dense_district: Points
) -> None:
    fc = cluster(dense_district, SIM_BBOX, 10)

    for feature in fc["features"]:
        lon, lat = feature["geometry"]["coordinates"]
        assert abs(lon - DISTRICT_A[0]) <= 0.001 + 1e-9
        assert abs(lat - DISTRICT_A[1]) <= 0.001 + 1e-9


# --- Zoom thresholds and expansion --------------------------------------------


def test_feature_count_never_decreases_as_zoom_increases(
    cluster: ClusterFn, mixed_city: Points
) -> None:
    counts = [
        len(cluster(mixed_city, WORLD_BBOX, z)["features"]) for z in range(MAX_ZOOM + 1)
    ]

    assert counts == sorted(counts), f"clusters merged while zooming in: {counts}"
    assert counts[0] < len(mixed_city)
    assert counts[-1] == len(mixed_city)


@pytest.mark.parametrize("zoom", EXPANDED_ZOOMS)
def test_all_markers_are_individual_above_cluster_max_zoom(
    cluster: ClusterFn, mixed_city: Points, zoom: int
) -> None:
    fc = cluster(mixed_city, WORLD_BBOX, zoom)

    assert_valid_response(fc, zoom)
    assert not any(is_cluster(f) for f in fc["features"])
    assert {f["id"] for f in fc["features"]} == {p["id"] for p in mixed_city}


def test_individual_markers_keep_palette_properties(cluster: ClusterFn) -> None:
    points = [
        make_point(
            "overflow-1",
            0.05,
            0.05,
            amount_bucket="overflow",
            road_condition="impassable",
        ),
        make_point("low-1", 0.06, 0.06, amount_bucket="low", road_condition="degraded"),
    ]
    fc = cluster(points, SIM_BBOX, CLUSTER_MAX_ZOOM + 1)

    by_id = {f["id"]: f["properties"] for f in fc["features"]}
    assert by_id["overflow-1"]["amount_bucket"] == "overflow"
    assert by_id["overflow-1"]["road_condition"] == "impassable"
    assert by_id["low-1"]["amount_bucket"] == "low"
    assert by_id["low-1"]["road_condition"] == "degraded"


def test_cluster_splits_exactly_at_its_expansion_zoom(cluster: ClusterFn) -> None:
    # Two reports ~250 m apart: clustered when zoomed out, separate when zoomed in.
    pair = [make_point("p1", 0.0500, 0.0500), make_point("p2", 0.0522, 0.0500)]
    zoom = 8
    (only,) = cluster(pair, SIM_BBOX, zoom)["features"]
    assert is_cluster(only)
    expansion = only["properties"]["expansion_zoom"]

    before = cluster(pair, SIM_BBOX, expansion - 1)["features"]
    after = cluster(pair, SIM_BBOX, expansion)["features"]

    assert len(before) == 1 and is_cluster(before[0])
    assert len(after) == 2 and not any(is_cluster(f) for f in after)


# --- Edge cases ----------------------------------------------------------------


@pytest.mark.parametrize("zoom", [MIN_ZOOM, 10, CLUSTER_MAX_ZOOM, MAX_ZOOM])
def test_empty_area_returns_empty_feature_collection(
    cluster: ClusterFn, zoom: int
) -> None:
    fc = cluster([], SIM_BBOX, zoom)

    assert fc == {"type": "FeatureCollection", "features": []}


@pytest.mark.parametrize("zoom", [MIN_ZOOM, 10, CLUSTER_MAX_ZOOM, MAX_ZOOM])
def test_single_point_is_never_a_cluster(cluster: ClusterFn, zoom: int) -> None:
    fc = cluster([make_point("solo", 0.05, 0.05)], SIM_BBOX, zoom)

    assert_valid_response(fc, zoom)
    (feature,) = fc["features"]
    assert not is_cluster(feature)
    assert feature["id"] == "solo"
    assert feature["geometry"]["coordinates"] == [0.05, 0.05]


def test_stacked_reports_on_one_spot_cluster_until_max_zoom(cluster: ClusterFn) -> None:
    # Many reports for the same bin share coordinates; they can never split by
    # distance, so they stay one cluster up to CLUSTER_MAX_ZOOM, then expand.
    stacked = [make_point(f"bin-{i}", 0.05, 0.05) for i in range(25)]

    at_max = cluster(stacked, SIM_BBOX, CLUSTER_MAX_ZOOM)["features"]
    assert len(at_max) == 1 and represented_points(at_max[0]) == 25
    assert at_max[0]["properties"]["expansion_zoom"] == CLUSTER_MAX_ZOOM + 1

    expanded = cluster(stacked, SIM_BBOX, CLUSTER_MAX_ZOOM + 1)["features"]
    assert len(expanded) == 25


def test_points_outside_viewport_are_excluded(
    cluster: ClusterFn, dense_district: Points
) -> None:
    far_away = [make_point(f"far-{i}", 30.0 + i * 0.0001, 10.0) for i in range(50)]

    fc = cluster(dense_district + far_away, SIM_BBOX, 10)

    assert total_points(fc) == len(dense_district)


def test_output_is_independent_of_input_order(
    cluster: ClusterFn, mixed_city: Points
) -> None:
    shuffled = mixed_city[:]
    random.Random(1).shuffle(shuffled)

    def summary(points: Points) -> list[tuple[Any, ...]]:
        fc = cluster(points, WORLD_BBOX, 12)
        return sorted(
            (
                round(f["geometry"]["coordinates"][0], 9),
                round(f["geometry"]["coordinates"][1], 9),
                represented_points(f),
            )
            for f in fc["features"]
        )

    # Required for the Redis viewport cache: same data, same answer.
    assert summary(mixed_city) == summary(shuffled)


@pytest.mark.parametrize("zoom", [MIN_ZOOM - 1, MAX_ZOOM + 1, 100])
def test_out_of_range_zoom_is_rejected(cluster: ClusterFn, zoom: int) -> None:
    with pytest.raises(ValueError):
        cluster([make_point("x", 0.05, 0.05)], SIM_BBOX, zoom)


def test_non_integer_zoom_is_rejected(cluster: ClusterFn) -> None:
    with pytest.raises((TypeError, ValueError)):
        cluster([make_point("x", 0.05, 0.05)], SIM_BBOX, 10.5)


def test_inverted_bbox_is_rejected(cluster: ClusterFn) -> None:
    with pytest.raises(ValueError):
        cluster([make_point("x", 0.05, 0.05)], (0.1, 0.1, 0.0, 0.0), 10)
