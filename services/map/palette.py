"""DWMS palette loader and resolver (Objective 2, Feature 25).

``services/map/style/palette.json`` is the single source of truth for every
colour, marker size, glyph and line pattern the map renders. This module is the
only place allowed to know about colour values: the Map service and both
frontends take style tokens from :meth:`Palette.style_properties` and
:meth:`Palette.legend` and never spell a colour themselves.

Two independent dimensions share one map:

* **waste amount**    -> marker fill colour, marker size, marker glyph
* **road condition**  -> line colour, width, dash pattern

Colour is never the only channel, which is what keeps the map readable for
colour-vision-deficient users and in greyscale print. ``load_palette`` refuses a
palette that breaks that promise (duplicate glyphs, duplicate dash signatures,
non-monotone marker sizes, range gaps, or a lowercase hex).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

__all__ = [
    "DEFAULT_PALETTE_PATH",
    "Palette",
    "PaletteError",
    "contrast_ratio",
    "flatten",
    "get_palette",
    "load_palette",
    "relative_luminance",
]

MAP_ROOT = Path(__file__).resolve().parent
DEFAULT_PALETTE_PATH = MAP_ROOT / "style" / "palette.json"

_HEX_RE = re.compile(r"^#[0-9A-F]{6}$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
_PATTERNS = frozenset({"solid", "dashed", "dotted", "cross-hatch"})
_RANGE_BUCKET_KEYS = ("min_exclusive", "max_inclusive")


class PaletteError(ValueError):
    """palette.json is missing, malformed, or internally inconsistent."""


# --------------------------------------------------------------------------- #
# colour maths: WCAG 2.2 relative luminance and contrast
# --------------------------------------------------------------------------- #
def _channels(hex_color: str) -> tuple[int, int, int]:
    if not isinstance(hex_color, str) or not _HEX_RE.match(hex_color):
        raise PaletteError(
            f"invalid colour {hex_color!r}: expected uppercase six-digit hex, e.g. "
            f"green is written with a leading zero-free uppercase pair"
        )
    return int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)


def _linear(channel: int) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    """WCAG 2.2 relative luminance in [0, 1]."""
    red, green, blue = _channels(hex_color)
    return 0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG 2.2 contrast ratio in [1, 21]."""
    one, two = relative_luminance(foreground), relative_luminance(background)
    lighter, darker = max(one, two), min(one, two)
    return (lighter + 0.05) / (darker + 0.05)


def flatten(hex_color: str, opacity: float, background: str) -> str:
    """Source-over composite of a translucent fill, returned as opaque hex."""
    if not 0.0 <= float(opacity) <= 1.0:
        raise PaletteError(f"opacity must be within [0, 1], got {opacity!r}")
    top = _channels(hex_color)
    under = _channels(background)
    mixed = [
        round(fg * float(opacity) + bg * (1.0 - float(opacity)))
        for fg, bg in zip(top, under)
    ]
    return "#{:02X}{:02X}{:02X}".format(*mixed)


# --------------------------------------------------------------------------- #
# validation: fail loudly at load time, not at render time
# --------------------------------------------------------------------------- #
def _hex(value: Any, pointer: str) -> str:
    if not isinstance(value, str) or not _HEX_RE.match(value):
        raise PaletteError(f"{pointer} must be uppercase six-digit hex, got {value!r}")
    return value


def _positive(value: Any, pointer: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or float(value) <= 0
    ):
        raise PaletteError(f"{pointer} must be a number greater than 0, got {value!r}")
    return float(value)


def _identifier(value: Any, pointer: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PaletteError(f"{pointer} must be a non-empty string, got {value!r}")
    return value


def _order(value: Any, pointer: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise PaletteError(f"{pointer} must be a positive integer, got {value!r}")
    return value


def _validate_amount_buckets(raw: Mapping[str, Any]) -> None:
    buckets = raw.get("amount_buckets")
    if not isinstance(buckets, list) or len(buckets) < 2:
        raise PaletteError("'amount_buckets' must be an array of at least two buckets")

    seen_ids: set[str] = set()
    seen_glyphs: set[str] = set()
    closed: list[tuple[float | None, float, str]] = []
    stale: list[str] = []
    ranked: list[tuple[int, float]] = []

    for index, bucket in enumerate(buckets):
        at = f"/amount_buckets/{index}"
        if not isinstance(bucket, dict):
            raise PaletteError(f"{at} must be an object")

        bucket_id = _identifier(bucket.get("id"), f"{at}/id")
        if bucket_id in seen_ids:
            raise PaletteError(f"duplicate amount bucket id {bucket_id!r}")
        seen_ids.add(bucket_id)

        _identifier(bucket.get("label"), f"{at}/label")
        _identifier(bucket.get("range_label"), f"{at}/range_label")
        _hex(bucket.get("fill"), f"{at}/fill")
        _hex(bucket.get("outline"), f"{at}/outline")
        _positive(bucket.get("size"), f"{at}/size")
        _order(bucket.get("order"), f"{at}/order")

        opacity = bucket.get("opacity")
        if (
            isinstance(opacity, bool)
            or not isinstance(opacity, (int, float))
            or not 0 < float(opacity) <= 1
        ):
            raise PaletteError(f"{at}/opacity must be within (0, 1], got {opacity!r}")

        glyph = _identifier(bucket.get("glyph"), f"{at}/glyph")
        if glyph in seen_glyphs:
            raise PaletteError(
                f"{at}/glyph {glyph!r} is already used: colour must never be the only channel, "
                f"so every bucket needs its own glyph"
            )
        seen_glyphs.add(glyph)

        rank = bucket.get("size_rank")
        if rank is None:
            if (
                bucket.get("min_exclusive") is not None
                or bucket.get("max_inclusive") is not None
            ):
                raise PaletteError(f"{at} is ranged, so it must declare a size_rank")
        else:
            ranked.append((_order(rank, f"{at}/size_rank"), float(bucket["size"])))

        lower, upper = (bucket.get(key) for key in _RANGE_BUCKET_KEYS)
        if lower is None and upper is None:
            stale.append(bucket_id)
            continue
        if isinstance(upper, bool) or not isinstance(upper, (int, float)):
            raise PaletteError(f"{at}/max_inclusive must be a number, got {upper!r}")
        if lower is not None and (
            isinstance(lower, bool) or not isinstance(lower, (int, float))
        ):
            raise PaletteError(
                f"{at}/min_exclusive must be a number or null, got {lower!r}"
            )
        closed.append(
            (None if lower is None else float(lower), float(upper), bucket_id)
        )

    if len(stale) != 1:
        raise PaletteError(
            f"exactly one bucket must have no range (the staleness fallback); found {stale}"
        )
    if not closed:
        raise PaletteError("at least one amount bucket must cover a numeric range")

    closed.sort(key=lambda item: item[1])
    expected_lower: float | None = None
    for lower, upper, bucket_id in closed:
        if lower != expected_lower:
            raise PaletteError(
                f"amount ranges must be contiguous: bucket {bucket_id!r} starts at {lower} "
                f"but the previous bucket ended at {expected_lower}"
            )
        expected_lower = upper
    if closed[-1][1] != 100:
        raise PaletteError(
            f"amount ranges must reach 100 %, highest is {closed[-1][1]}"
        )

    ranked.sort()
    if [rank for rank, _ in ranked] != list(range(1, len(ranked) + 1)):
        raise PaletteError(
            f"size_rank values must be 1..{len(ranked)} without gaps or repeats"
        )
    sizes = [size for _, size in ranked]
    if any(later < earlier for earlier, later in itertools.pairwise(sizes)):
        raise PaletteError(
            f"marker size must not shrink as severity rises (found {sizes}); size is a "
            f"redundant channel for amount, so it has to follow the ramp"
        )


def _validate_road_conditions(raw: Mapping[str, Any]) -> None:
    roads = raw.get("road_conditions")
    if not isinstance(roads, list) or len(roads) < 2:
        raise PaletteError(
            "'road_conditions' must be an array of at least two conditions"
        )

    seen_ids: set[str] = set()
    signatures: dict[tuple[Any, ...], str] = {}

    for index, road in enumerate(roads):
        at = f"/road_conditions/{index}"
        if not isinstance(road, dict):
            raise PaletteError(f"{at} must be an object")

        road_id = _identifier(road.get("id"), f"{at}/id")
        if road_id in seen_ids:
            raise PaletteError(f"duplicate road condition id {road_id!r}")
        seen_ids.add(road_id)

        _identifier(road.get("label"), f"{at}/label")
        _identifier(road.get("range_label"), f"{at}/range_label")
        _hex(road.get("stroke"), f"{at}/stroke")
        _positive(road.get("width"), f"{at}/width")
        _order(road.get("order"), f"{at}/order")

        pattern = road.get("pattern")
        if pattern not in _PATTERNS:
            raise PaletteError(
                f"{at}/pattern must be one of {sorted(_PATTERNS)}, got {pattern!r}"
            )

        dash = road.get("dash")
        if pattern in {"dashed", "dotted"}:
            if (
                not isinstance(dash, list)
                or len(dash) != 2
                or any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or value <= 0
                    for value in dash
                )
            ):
                raise PaletteError(
                    f"{at}/dash must be two positive numbers for pattern {pattern!r}"
                )
            signature: tuple[Any, ...] = tuple(float(value) for value in dash)
        else:
            if dash is not None:
                raise PaletteError(f"{at}/dash must be null for pattern {pattern!r}")
            signature = (pattern,)

        if pattern == "cross-hatch":
            for key in ("hatch_width", "hatch_gap"):
                _positive(road.get(key), f"{at}/{key}")
        else:
            for key in ("hatch_width", "hatch_gap"):
                if road.get(key) is not None:
                    raise PaletteError(
                        f"{at}/{key} is only valid for the cross-hatch pattern"
                    )

        if signature in signatures:
            raise PaletteError(
                f"{at}/pattern repeats the style of {signatures[signature]!r}: road conditions "
                f"must stay distinguishable without colour"
            )
        signatures[signature] = road_id

    casing = raw.get("road_casing")
    if casing is not None:
        if not isinstance(casing, dict):
            raise PaletteError("'road_casing' must be an object")
        _hex(casing.get("stroke"), "/road_casing/stroke")
        opacity = casing.get("opacity")
        if (
            isinstance(opacity, bool)
            or not isinstance(opacity, (int, float))
            or not 0 < float(opacity) <= 1
        ):
            raise PaletteError(
                f"/road_casing/opacity must be within (0, 1], got {opacity!r}"
            )
        extra = casing.get("extra_width")
        if (
            isinstance(extra, bool)
            or not isinstance(extra, (int, float))
            or float(extra) < 0
        ):
            raise PaletteError(
                f"/road_casing/extra_width must be a number >= 0, got {extra!r}"
            )


def _validate(raw: Any) -> None:
    if not isinstance(raw, dict):
        raise PaletteError("palette must be a JSON object")

    version = raw.get("version")
    if not isinstance(version, str) or not _SEMVER_RE.match(version):
        raise PaletteError(
            f"'version' must be semver MAJOR.MINOR.PATCH, got {version!r}"
        )

    defaults = raw.get("defaults")
    if not isinstance(defaults, dict):
        raise PaletteError("'defaults' must be an object")
    for key in ("basemap_reference", "legend_text", "legend_background"):
        _hex(defaults.get(key), f"/defaults/{key}")
    for key in ("marker_outline_width", "min_graphic_contrast", "min_text_contrast"):
        _positive(defaults.get(key), f"/defaults/{key}")

    staleness = raw.get("staleness")
    if not isinstance(staleness, dict):
        raise PaletteError("'staleness' must be an object")
    _positive(staleness.get("ttl_hours"), "/staleness/ttl_hours")
    _identifier(staleness.get("fallback_bucket"), "/staleness/fallback_bucket")

    _validate_amount_buckets(raw)
    _validate_road_conditions(raw)

    bucket_ids = {bucket["id"] for bucket in raw["amount_buckets"]}
    if staleness["fallback_bucket"] not in bucket_ids:
        raise PaletteError(
            f"/staleness/fallback_bucket {staleness['fallback_bucket']!r} is not an amount bucket"
        )


def _content_digest(raw: Mapping[str, Any]) -> str:
    """sha256 of the palette's content, independent of how the JSON is formatted.

    Key order, indentation and whitespace are normalised away, so the digest changes
    only when the palette actually says something different.
    """
    encoded = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# the palette
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Palette:
    """A validated, immutable palette. Build one with :func:`load_palette`."""

    version: str
    content_hash: str
    source: Path
    defaults: Mapping[str, Any]
    staleness: Mapping[str, Any]
    amount_buckets: tuple[Mapping[str, Any], ...]
    road_conditions: tuple[Mapping[str, Any], ...]
    road_casing: Mapping[str, Any] | None

    # -- metadata -----------------------------------------------------------
    @property
    def ttl(self) -> timedelta:
        return timedelta(hours=float(self.staleness["ttl_hours"]))

    @property
    def etag(self) -> str:
        """Cache validator for the viewport endpoint, derived from the palette's content.

        Hashing the content instead of the version means an edit that forgot to bump
        ``version`` still misses every cache: the ETag moves because the data behind
        it moved, not because someone remembered to change a number.
        """
        return f'W/"dwms-palette-{self.content_hash[:16]}"'

    # -- lookups ------------------------------------------------------------
    def bucket(self, bucket_id: str) -> Mapping[str, Any]:
        for candidate in self.amount_buckets:
            if candidate["id"] == bucket_id:
                return candidate
        raise PaletteError(
            f"unknown amount bucket {bucket_id!r}; known: {[b['id'] for b in self.amount_buckets]}"
        )

    def road(self, condition_id: str) -> Mapping[str, Any]:
        for candidate in self.road_conditions:
            if candidate["id"] == condition_id:
                return candidate
        raise PaletteError(
            f"unknown road condition {condition_id!r}; known: "
            f"{[r['id'] for r in self.road_conditions]}"
        )

    @property
    def stale_bucket(self) -> Mapping[str, Any]:
        return self.bucket(self.staleness["fallback_bucket"])

    def composite_on_basemap(self, bucket: Mapping[str, Any]) -> str:
        """The fill as it actually appears over the reference basemap."""
        return flatten(
            bucket["fill"], float(bucket["opacity"]), self.defaults["basemap_reference"]
        )

    # -- resolution ---------------------------------------------------------
    def amount_bucket(
        self,
        percent: float | None = None,
        *,
        flagged: bool = False,
        reported_at: datetime | None = None,
        now: datetime | None = None,
    ) -> Mapping[str, Any]:
        """Resolve the amount bucket for a report.

        ``flagged`` marks an operator escalation and always wins. ``reported_at``
        is optional; when supplied, a report older than the TTL falls back to the
        staleness bucket so a colour implying "overflow" is never trusted
        indefinitely.
        """
        if flagged:
            return self.bucket("overflow")
        if percent is None:
            return self.stale_bucket
        if isinstance(percent, bool) or not isinstance(percent, (int, float)):
            raise PaletteError(f"percent must be a number or None, got {percent!r}")
        if math.isnan(float(percent)):
            raise PaletteError("percent must not be NaN")
        if not 0 <= float(percent) <= 100:
            raise PaletteError(f"percent must be within [0, 100], got {percent!r}")

        if reported_at is not None:
            reference = now or datetime.now(UTC)
            reported = reported_at
            if reported.tzinfo is None:
                reported = reported.replace(tzinfo=UTC)
            if reference.tzinfo is None:
                reference = reference.replace(tzinfo=UTC)
            if reference - reported > self.ttl:
                return self.stale_bucket

        for bucket in self.amount_buckets:
            lower, upper = bucket["min_exclusive"], bucket["max_inclusive"]
            if upper is None:
                continue
            if (lower is None or float(percent) > lower) and float(percent) <= upper:
                return bucket
        raise PaletteError(f"no amount bucket covers {percent!r} %")

    # -- rendering contracts -------------------------------------------------
    def style_properties(
        self,
        amount: Mapping[str, Any],
        road: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Style tokens embedded in GeoJSON features, so no client hardcodes a colour."""
        tokens: dict[str, Any] = {
            "palette_version": self.version,
            "amount_bucket": amount["id"],
            "marker_fill": amount["fill"],
            "marker_opacity": float(amount["opacity"]),
            "marker_outline": amount["outline"],
            "marker_outline_width": float(self.defaults["marker_outline_width"]),
            "marker_size": float(amount["size"]),
            "marker_glyph": amount["glyph"],
        }
        if road is not None:
            tokens.update(
                {
                    "road_condition": road["id"],
                    "road_stroke": road["stroke"],
                    "road_width": float(road["width"]),
                    "road_pattern": road["pattern"],
                    "road_dash": list(road["dash"]) if road["dash"] else None,
                    "road_hatch_width": float(road["hatch_width"])
                    if road.get("hatch_width") is not None
                    else None,
                    "road_hatch_gap": float(road["hatch_gap"])
                    if road.get("hatch_gap") is not None
                    else None,
                }
            )
            if self.road_casing is not None:
                tokens["road_casing"] = self.road_casing["stroke"]
                tokens["road_casing_opacity"] = float(self.road_casing["opacity"])
                tokens["road_casing_width"] = float(road["width"]) + float(
                    self.road_casing["extra_width"]
                )
        return tokens

    def legend(self) -> dict[str, Any]:
        """Payload for the mandatory legend: both dimensions, no hovering required."""
        return {
            "version": self.version,
            "dimensions": [
                {
                    "id": "amount",
                    "title": "Waste amount",
                    "channel": "marker fill + size + glyph",
                    "entries": [
                        {
                            "id": bucket["id"],
                            "label": bucket["label"],
                            "range": bucket["range_label"],
                            "fill": bucket["fill"],
                            "fill_on_basemap": self.composite_on_basemap(bucket),
                            "opacity": float(bucket["opacity"]),
                            "outline": bucket["outline"],
                            "size": float(bucket["size"]),
                            "glyph": bucket["glyph"],
                        }
                        for bucket in sorted(
                            self.amount_buckets, key=lambda item: item["order"]
                        )
                    ],
                },
                {
                    "id": "road",
                    "title": "Road condition",
                    "channel": "line colour + width + dash pattern",
                    "entries": [
                        {
                            "id": road["id"],
                            "label": road["label"],
                            "range": road["range_label"],
                            "stroke": road["stroke"],
                            "width": float(road["width"]),
                            "pattern": road["pattern"],
                            "dash": list(road["dash"]) if road["dash"] else None,
                            "hatch_width": float(road["hatch_width"])
                            if road.get("hatch_width") is not None
                            else None,
                            "hatch_gap": float(road["hatch_gap"])
                            if road.get("hatch_gap") is not None
                            else None,
                        }
                        for road in sorted(
                            self.road_conditions, key=lambda item: item["order"]
                        )
                    ],
                },
            ],
            "notes": [
                (
                    "Colour is never the only channel: amount also varies by glyph and size, "
                    "road condition also varies by dash pattern."
                ),
                (
                    f"Reports older than {self.staleness['ttl_hours']} h render as "
                    f"'{self.stale_bucket['label']}'."
                ),
            ],
        }


# --------------------------------------------------------------------------- #
# loading
# --------------------------------------------------------------------------- #
def load_palette(path: str | Path | None = None) -> Palette:
    """Read, validate and return a palette. Raises :class:`PaletteError`."""
    source = Path(path) if path is not None else DEFAULT_PALETTE_PATH
    try:
        text = source.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise PaletteError(f"palette file not found: {source}") from None
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PaletteError(
            f"{source}: invalid JSON at line {exc.lineno}: {exc.msg}"
        ) from None

    _validate(raw)
    return Palette(
        version=raw["version"],
        content_hash=_content_digest(raw),
        source=source,
        defaults=raw["defaults"],
        staleness=raw["staleness"],
        amount_buckets=tuple(raw["amount_buckets"]),
        road_conditions=tuple(raw["road_conditions"]),
        road_casing=raw.get("road_casing"),
    )


@lru_cache(maxsize=4)
def _cached(path: str, modified_ns: int) -> Palette:
    return load_palette(path)


def get_palette(path: str | Path | None = None) -> Palette:
    """Cached palette for request handling; re-reads only when the file changes.

    A missing file raises :class:`PaletteError`, like :func:`load_palette`, so a
    caller on a request path never has to catch two different error types.
    """
    source = Path(path) if path is not None else DEFAULT_PALETTE_PATH
    try:
        modified_ns = source.stat().st_mtime_ns
    except OSError:
        raise PaletteError(f"palette file not found: {source}") from None
    return _cached(str(source.resolve()), modified_ns)
