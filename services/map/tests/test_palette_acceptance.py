"""Acceptance checks for Feature 25's palette and redundant map encodings."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


@pytest.fixture()
def palette_module():
    if importlib.util.find_spec("palette") is None:
        if os.environ.get("DWMS_REQUIRE_PALETTE_IMPL") == "1":
            raise ModuleNotFoundError(
                "Feature 25 palette implementation is required but was not found"
            )
        pytest.skip("Feature 25 palette implementation has not landed on this branch")
    return importlib.import_module("palette")


@pytest.fixture()
def palette(palette_module):
    return palette_module.get_palette()


def test_amount_buckets_match_the_six_specified_colours(palette):
    expected = {
        "clear": "#2E7D32",
        "low": "#F9A825",
        "moderate": "#EF6C00",
        "high": "#C62828",
        "overflow": "#6A1B9A",
        "unknown": "#9E9E9E",
    }

    assert {
        bucket["id"]: bucket["fill"] for bucket in palette.amount_buckets
    } == expected


def test_marker_sizes_strictly_increase_with_severity(palette):
    ranked = sorted(
        (
            bucket
            for bucket in palette.amount_buckets
            if bucket["size_rank"] is not None
        ),
        key=lambda bucket: bucket["size_rank"],
    )
    sizes = [bucket["size"] for bucket in ranked]

    assert all(previous < current for previous, current in pairwise(sizes))


def test_stale_report_renders_unknown_grey_at_half_opacity(palette):
    bucket = palette.amount_bucket(
        75,
        reported_at=NOW - timedelta(days=8),
        now=NOW,
    )
    tokens = palette.style_properties(bucket)

    assert bucket["id"] == "unknown"
    assert tokens["marker_fill"] == "#9E9E9E"
    assert tokens["marker_opacity"] == 0.5


def test_map_style_tokens_preserve_marker_and_road_encodings(palette):
    for bucket in palette.amount_buckets:
        tokens = palette.style_properties(bucket)
        assert tokens["marker_fill"] == bucket["fill"]
        assert tokens["marker_opacity"] == float(bucket["opacity"])
        assert tokens["marker_size"] == float(bucket["size"])
        assert tokens["marker_glyph"] == bucket["glyph"]

    expected_road_styles = {
        "good": ("solid", None),
        "degraded": ("dashed", (6, 4)),
        "unpaved": ("dotted", (1, 3)),
        "impassable": ("cross-hatch", None),
    }
    actual_road_styles = {
        road["id"]: (road["pattern"], tuple(road["dash"]) if road["dash"] else None)
        for road in palette.road_conditions
    }
    assert actual_road_styles == expected_road_styles

    amount = palette.bucket("clear")
    for road in palette.road_conditions:
        tokens = palette.style_properties(amount, road)
        assert tokens["road_stroke"] == road["stroke"]
        assert tokens["road_width"] == float(road["width"])
        assert tokens["road_pattern"] == road["pattern"]
        assert tokens["road_dash"] == (list(road["dash"]) if road["dash"] else None)


def test_all_road_strokes_meet_the_graphic_contrast_threshold(palette, palette_module):
    basemap = palette.defaults["basemap_reference"]
    minimum = float(palette.defaults["min_graphic_contrast"])

    for road in palette.road_conditions:
        ratio = palette_module.contrast_ratio(road["stroke"], basemap)
        assert ratio >= minimum, (
            f"{road['id']} road stroke contrast is {ratio:.2f}:1; "
            f"minimum is {minimum:.1f}:1"
        )
