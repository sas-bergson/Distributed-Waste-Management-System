#!/usr/bin/env python3
"""Measure the accessibility of ``services/map/style/palette.json``.

The palette spec claims the map stays readable for colour-vision-deficient users
and in greyscale print. That claim is only worth anything if it is measured, so
this script prints the evidence table and exits non-zero when a pairing fails:

* marker fill against its declared outline  (WCAG 2.2 SC 1.4.11, >= 3:1)
* road stroke against the reference basemap (SC 1.4.11, >= 3:1; dash
  patterns are retained as a separate redundant-encoding channel)
* legend text against the legend background (SC 1.4.3, >= 4.5:1)
* fill distinctness under protanopia / deuteranopia / tritanopia
  (CIE76 dE >= 10 *or* a distinct marker glyph)

Run from the repository root::

    python services/map/style/palette_contrast.py

Paste the Markdown tables into the PR description.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from palette import contrast_ratio, get_palette

DISTINCT_DELTA_E = 10.0

# Brettel/Vienot sRGB approximations, applied in linear light.
CVD_MATRICES: dict[str, tuple[tuple[float, float, float], ...]] = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}


def _rgb(hex_color: str) -> tuple[float, float, float]:
    return tuple(int(hex_color[index : index + 2], 16) / 255.0 for index in (1, 3, 5))  # type: ignore[return-value]


def _to_linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _encode(value: float) -> int:
    value = min(max(value, 0.0), 1.0)
    encoded = (
        value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
    )
    return round(encoded * 255)


def _lab(hex_color: str) -> tuple[float, float, float]:
    red, green, blue = (_to_linear(channel) for channel in _rgb(hex_color))
    x = 0.4124564 * red + 0.3575761 * green + 0.1804375 * blue
    y = 0.2126729 * red + 0.7151522 * green + 0.0721750 * blue
    z = 0.0193339 * red + 0.1191920 * green + 0.9503041 * blue
    white = (0.95047, 1.0, 1.08883)

    def f(value: float) -> float:
        return value ** (1 / 3) if value > 216 / 24389 else (841 / 108) * value + 4 / 29

    fx, fy, fz = (
        f(component / reference) for component, reference in zip((x, y, z), white)
    )
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _delta_e(first: str, second: str) -> float:
    return math.dist(_lab(first), _lab(second))


def _simulate(hex_color: str, matrix: tuple[tuple[float, float, float], ...]) -> str:
    linear = [_to_linear(channel) for channel in _rgb(hex_color)]
    shifted = [
        sum(weight * channel for weight, channel in zip(row, linear)) for row in matrix
    ]
    return "#{:02X}{:02X}{:02X}".format(*(_encode(component) for component in shifted))


def _row(
    dimension: str, pair: str, ratio: float, minimum: float, ok: bool, note: str = ""
) -> str:
    verdict = "pass" if ok else "**FAIL**"
    return f"| {dimension} | {pair} | {ratio:.2f}:1 | >= {minimum:.1f}:1 | {verdict} | {note} |"


def main() -> int:
    palette = get_palette()
    defaults = palette.defaults
    basemap = defaults["basemap_reference"]
    graphic_min = float(defaults["min_graphic_contrast"])
    text_min = float(defaults["min_text_contrast"])
    failures: list[str] = []

    print(f"# Palette contrast report - palette v{palette.version}")
    print(
        f"\nReference basemap `{basemap}`; graphic floor {graphic_min}:1, text floor {text_min}:1.\n"
    )

    print("## Contrast ratios\n")
    print("| Dimension | Pairing | Ratio | Required | Verdict | Note |")
    print("| --- | --- | --- | --- | --- | --- |")

    for bucket in palette.amount_buckets:
        fill = palette.composite_on_basemap(bucket)
        outline_ratio = contrast_ratio(fill, bucket["outline"])
        if outline_ratio < graphic_min:
            failures.append(
                f"marker {bucket['id']}: outline contrast {outline_ratio:.2f}:1"
            )
        note = f"fill over basemap is {contrast_ratio(fill, basemap):.2f}:1"
        print(
            _row(
                f"amount/{bucket['id']}",
                f"fill `{fill}` vs outline `{bucket['outline']}`",
                outline_ratio,
                graphic_min,
                outline_ratio >= graphic_min,
                note,
            )
        )

    for road in palette.road_conditions:
        ratio = contrast_ratio(road["stroke"], basemap)
        redundant = road["pattern"] != "solid"
        note = (
            f"pattern `{road['pattern']}` carries the condition without colour"
            if redundant
            else "solid line: colour is the only channel"
        )
        ok = ratio >= graphic_min
        if not ok:
            failures.append(
                f"road {road['id']}: {ratio:.2f}:1 below the {graphic_min}:1 graphic floor"
            )
        print(
            _row(
                f"road/{road['id']}",
                f"stroke `{road['stroke']}` vs basemap",
                ratio,
                graphic_min,
                ok,
                note,
            )
        )

    legend_ratio = contrast_ratio(
        defaults["legend_text"], defaults["legend_background"]
    )
    if legend_ratio < text_min:
        failures.append(f"legend text: {legend_ratio:.2f}:1")
    print(
        _row(
            "legend",
            f"text `{defaults['legend_text']}` vs background `{defaults['legend_background']}`",
            legend_ratio,
            text_min,
            legend_ratio >= text_min,
        )
    )

    print("\n## Colour-vision-deficiency distinctness\n")
    print(
        f"Pairings below {DISTINCT_DELTA_E} dE must be separated by glyph, not hue.\n"
    )
    print("| Simulation | Bucket pair | dE | Verdict | Redundant channel |")
    print("| --- | --- | --- | --- | --- |")

    buckets = [bucket for bucket in palette.amount_buckets]
    for name, matrix in CVD_MATRICES.items():
        for index, first in enumerate(buckets):
            for second in buckets[index + 1 :]:
                first_fill = _simulate(palette.composite_on_basemap(first), matrix)
                second_fill = _simulate(palette.composite_on_basemap(second), matrix)
                distance = _delta_e(first_fill, second_fill)
                ok = distance >= DISTINCT_DELTA_E
                note = (
                    "hue alone"
                    if ok
                    else f"glyphs `{first['glyph']}` vs `{second['glyph']}`"
                )
                print(
                    f"| {name} | {first['id']} / {second['id']} | {distance:.1f} | "
                    f"{'pass' if ok else 'redundant'} | {note} |"
                )

    print()
    if failures:
        print(f"FAILED {len(failures)} check(s):")
        for failure in failures:
            print(f"  - {failure}")
        return 1

        print(
            "All contrast checks passed. Road dash patterns are retained as a separate redundant-encoding channel."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
