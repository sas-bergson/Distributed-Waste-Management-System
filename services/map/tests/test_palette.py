"""Unit tests for the DWMS palette loader (Feature 25, ``feat/obj2/palette``).

The palette is Objective 2's specification made executable. These tests are what
stop a component quietly inventing a colour, and what keeps the map readable
when colour is unavailable.

Run from the repository root::

    python -m pytest services/map/tests -q
"""

from __future__ import annotations

import copy
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jsonschema
import pytest
from palette import (
    DEFAULT_PALETTE_PATH,
    PaletteError,
    contrast_ratio,
    get_palette,
    load_palette,
)

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
SERVICE_ROOT = Path(__file__).resolve().parents[1]
HEX_LITERAL = re.compile(r"#[0-9A-Fa-f]{6}\b")


@pytest.fixture(scope="module")
def palette():
    return get_palette()


@pytest.fixture(scope="module")
def raw_palette():
    return json.loads(DEFAULT_PALETTE_PATH.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# identity and caching
# --------------------------------------------------------------------------- #
def test_palette_is_versioned(palette):
    assert re.fullmatch(r"\d+\.\d+\.\d+", palette.version)


def test_etag_changes_when_the_palette_content_changes(palette, tmp_path, raw_palette):
    """A silent edit must invalidate caches even though `version` never moved."""
    edited = copy.deepcopy(raw_palette)
    edited["amount_buckets"][1]["fill"] = "#F9A826"
    path = tmp_path / "palette.json"
    path.write_text(json.dumps(edited), encoding="utf-8")
    reloaded = load_palette(path)

    assert reloaded.version == palette.version, "this edit deliberately skips the bump"
    assert reloaded.content_hash != palette.content_hash
    assert reloaded.etag != palette.etag


def test_etag_changes_when_the_version_changes(palette, tmp_path, raw_palette):
    bumped = copy.deepcopy(raw_palette)
    major, minor, patch = (int(part) for part in palette.version.split("."))
    bumped["version"] = f"{major}.{minor}.{patch + 1}"
    path = tmp_path / "palette.json"
    path.write_text(json.dumps(bumped), encoding="utf-8")

    assert load_palette(path).etag != palette.etag


def test_etag_ignores_json_formatting(palette, tmp_path, raw_palette):
    """Indentation and key order are not palette content, so they must not bust caches."""
    path = tmp_path / "palette.json"
    path.write_text(json.dumps(raw_palette, indent=8), encoding="utf-8")

    assert load_palette(path).etag == palette.etag


# --------------------------------------------------------------------------- #
# the palette must match its schema
# --------------------------------------------------------------------------- #
SCHEMA_PATH = SERVICE_ROOT / "style" / "palette.schema.json"


@pytest.fixture(scope="module")
def schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def test_palette_matches_its_schema(raw_palette, schema):
    """palette.json is the source of truth, so its schema has to actually hold."""
    jsonschema.Draft202012Validator.check_schema(schema)
    errors = sorted(
        jsonschema.Draft202012Validator(schema).iter_errors(raw_palette),
        key=lambda error: [str(part) for part in error.absolute_path],
    )
    assert not errors, "palette.json violates palette.schema.json:\n" + "\n".join(
        f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: "
        f"{error.message}"
        for error in errors
    )


# --------------------------------------------------------------------------- #
# Dimension A: amount resolution
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("percent", "expected"),
    [
        (0, "empty"),
        (10, "empty"),
        (10.5, "low"),
        (40, "low"),
        (40.5, "moderate"),
        (70, "moderate"),
        (70.5, "high"),
        (90, "high"),
        (90.5, "overflow"),
        (100, "overflow"),
    ],
)
def test_amount_bucket_boundaries(palette, percent, expected):
    assert palette.amount_bucket(percent)["id"] == expected


def test_flagged_report_is_overflow_even_when_fresh(palette):
    bucket = palette.amount_bucket(
        5, flagged=True, reported_at=NOW - timedelta(hours=1), now=NOW
    )
    assert bucket["id"] == "overflow"


def test_missing_percentage_is_unknown(palette):
    assert palette.amount_bucket(None)["id"] == "unknown"


def test_report_past_the_ttl_is_unknown(palette):
    bucket = palette.amount_bucket(95, reported_at=NOW - timedelta(hours=169), now=NOW)
    assert bucket["id"] == "unknown"


def test_report_at_exactly_the_ttl_is_still_fresh(palette):
    bucket = palette.amount_bucket(95, reported_at=NOW - timedelta(hours=168), now=NOW)
    assert bucket["id"] == "overflow"


def test_naive_timestamps_are_read_as_utc(palette):
    bucket = palette.amount_bucket(
        95, reported_at=datetime(2026, 2, 20, 12, 0), now=NOW
    )
    assert bucket["id"] == "unknown"


@pytest.mark.parametrize("percent", [-0.1, 100.1, float("nan"), float("inf")])
def test_percentage_outside_range_is_rejected(palette, percent):
    with pytest.raises(PaletteError):
        palette.amount_bucket(percent)


# --------------------------------------------------------------------------- #
# the legend is a required component, so its payload is tested
# --------------------------------------------------------------------------- #
def test_legend_covers_both_dimensions(palette):
    legend = palette.legend()
    assert legend["version"] == palette.version
    assert [dimension["id"] for dimension in legend["dimensions"]] == ["amount", "road"]

    amount_entries = legend["dimensions"][0]["entries"]
    assert [entry["id"] for entry in amount_entries] == [
        "empty",
        "low",
        "moderate",
        "high",
        "overflow",
        "unknown",
    ]
    assert all(entry["label"] and entry["range"] for entry in amount_entries)

    road_entries = legend["dimensions"][1]["entries"]
    assert road_entries[-1]["pattern"] == "cross-hatch"
    assert all(entry["label"] for entry in road_entries)


# --------------------------------------------------------------------------- #
# redundant encoding: colour is never the only channel
# --------------------------------------------------------------------------- #
def test_marker_glyphs_are_unique(palette):
    glyphs = [bucket["glyph"] for bucket in palette.amount_buckets]
    assert len(glyphs) == len(set(glyphs))


def test_marker_size_never_decreases_with_severity(palette):
    ranked = sorted(
        (
            bucket
            for bucket in palette.amount_buckets
            if bucket["size_rank"] is not None
        ),
        key=lambda bucket: bucket["size_rank"],
    )
    sizes = [bucket["size"] for bucket in ranked]
    assert sizes == sorted(sizes)


def test_marker_outline_meets_graphic_contrast(palette):
    minimum = float(palette.defaults["min_graphic_contrast"])
    for bucket in palette.amount_buckets:
        fill = palette.composite_on_basemap(bucket)
        ratio = contrast_ratio(fill, bucket["outline"])
        assert ratio >= minimum, (
            f"{bucket['id']} outline is only {ratio:.2f}:1 against its fill"
        )


def test_legend_text_meets_text_contrast(palette):
    ratio = contrast_ratio(
        palette.defaults["legend_text"], palette.defaults["legend_background"]
    )
    assert ratio >= float(palette.defaults["min_text_contrast"]), (
        f"legend text is {ratio:.2f}:1"
    )


def test_road_conditions_are_distinguishable_without_colour(palette):
    signatures = {
        (road["pattern"], tuple(road["dash"]) if road["dash"] else None)
        for road in palette.road_conditions
    }
    assert len(signatures) == len(palette.road_conditions)


# --------------------------------------------------------------------------- #
# the GeoJSON contract
# --------------------------------------------------------------------------- #
def test_style_properties_come_from_the_palette(palette):
    amount = palette.amount_bucket(85)
    road = palette.road("unpaved")
    tokens = palette.style_properties(amount, road)

    assert tokens["marker_fill"] == amount["fill"]
    assert tokens["marker_glyph"] == amount["glyph"]
    assert tokens["amount_bucket"] == "high"
    assert tokens["road_dash"] == list(road["dash"])
    assert tokens["palette_version"] == palette.version
    assert tokens["road_casing"] is not None


def test_style_properties_expose_cross_hatch_geometry(palette):
    amount = palette.amount_bucket(95)
    impassable = palette.road("impassable")
    tokens = palette.style_properties(amount, impassable)

    assert tokens["road_hatch_width"] == float(impassable["hatch_width"])
    assert tokens["road_hatch_gap"] == float(impassable["hatch_gap"])

    solid = palette.style_properties(amount, palette.road("good"))
    assert solid["road_hatch_width"] is None
    assert solid["road_hatch_gap"] is None


def test_legend_exposes_cross_hatch_geometry(palette):
    roads = {
        entry["id"]: entry for entry in palette.legend()["dimensions"][1]["entries"]
    }
    impassable = palette.road("impassable")

    assert roads["impassable"]["hatch_width"] == float(impassable["hatch_width"])
    assert roads["impassable"]["hatch_gap"] == float(impassable["hatch_gap"])
    assert roads["good"]["hatch_width"] is None
    assert roads["good"]["hatch_gap"] is None


def test_no_hex_literals_outside_the_palette():
    offenders = []
    for path in sorted(SERVICE_ROOT.rglob("*.py")):
        if "tests" in path.parts:
            continue
        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if HEX_LITERAL.search(line):
                offenders.append(
                    f"{path.relative_to(SERVICE_ROOT)}:{number}: {line.strip()}"
                )
    assert not offenders, "colour values belong in style/palette.json:\n" + "\n".join(
        offenders
    )


# --------------------------------------------------------------------------- #
# a broken palette must not reach the renderer
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda raw: raw.pop("version"), id="missing-version"),
        pytest.param(
            lambda raw: raw["amount_buckets"][1].update(glyph="circle"),
            id="duplicate-glyph",
        ),
        pytest.param(
            lambda raw: raw["amount_buckets"][2].update(min_exclusive=39),
            id="range-gap",
        ),
        pytest.param(
            lambda raw: raw["amount_buckets"][0].update(fill="#2e7d32"),
            id="lowercase-hex",
        ),
        pytest.param(
            lambda raw: raw["road_conditions"][1].update(dash=[1, 3]),
            id="duplicate-road-signature",
        ),
        pytest.param(
            lambda raw: raw["amount_buckets"][4].update(size=8),
            id="shrinking-marker-size",
        ),
        pytest.param(
            lambda raw: raw["amount_buckets"][5].update(min_exclusive=95),
            id="two-ranged-stale-buckets",
        ),
        pytest.param(
            lambda raw: raw["defaults"].update(min_text_contrast=0),
            id="absurd-contrast-floor",
        ),
        pytest.param(
            lambda raw: raw["road_conditions"][0].update(dash=[6, 4]),
            id="dash-on-solid-line",
        ),
        pytest.param(
            lambda raw: raw["road_casing"].pop("opacity"),
            id="missing-casing-opacity",
        ),
        pytest.param(
            lambda raw: raw["road_conditions"][3].pop("hatch_gap"),
            id="missing-hatch-gap",
        ),
        pytest.param(
            lambda raw: raw["road_conditions"][0].update(hatch_width=1),
            id="hatch-on-solid-line",
        ),
    ],
)
def test_inconsistent_palettes_are_rejected(tmp_path, raw_palette, mutate):
    raw = copy.deepcopy(raw_palette)
    mutate(raw)
    broken = tmp_path / "palette.json"
    broken.write_text(json.dumps(raw), encoding="utf-8")

    with pytest.raises(PaletteError):
        load_palette(broken)


def test_missing_palette_file_reports_its_path(tmp_path):
    with pytest.raises(PaletteError, match="not found"):
        load_palette(tmp_path / "absent.json")


def test_get_palette_reports_a_missing_file_as_palette_error(tmp_path):
    """A request-path caller sees the loader's own error type, not FileNotFoundError."""
    with pytest.raises(PaletteError, match="not found"):
        get_palette(tmp_path / "absent.json")
