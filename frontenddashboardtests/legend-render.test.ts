/**
 * Feature 26 (Road style & legend) - TEST role
 * Branch: test/obj2/legend-render      Objective: 2
 *
 * States the EXPECTED behaviour from the README "Map & Color Palette
 * Specification" and CONTRIBUTING "Mapping & Frontend". Does not implement
 * the feature. Depends on Feature 25 (services/map/style/palette.json).
 *
 * No colour hex values are hard-coded here: colours are always read from
 * palette.json, so a palette change (e.g. via an ADR) never breaks these tests.
 *
 * ASSUMPTION: the key names below (road_conditions[].id/stroke/pattern/dash/
 * width, amount_buckets[].fill/glyph) come from the Feature 25 branch
 * feat/obj2/palette, which is not merged yet. Re-check them once it is.
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const REPO_ROOT = resolve(__dirname, "..");
const PALETTE_PATH = join(REPO_ROOT, "services/map/style/palette.json");
const DASHBOARD_SRC = join(REPO_ROOT, "frontend/dashboard/src");

// README Dimension B: the four road conditions and their line styles.
const EXPECTED_ROAD_PATTERNS: Record<string, string> = {
  good: "solid",
  degraded: "dashed",
  unpaved: "dotted",
  impassable: "cross-hatch",
};

type RoadCondition = {
  id: string;
  stroke: string;
  width: number;
  pattern: string;
  dash: number[] | null;
};
type AmountBucket = { id: string; fill: string; glyph: string };
type Palette = {
  road_conditions: RoadCondition[];
  amount_buckets: AmountBucket[];
};

const HEX = /^#[0-9a-fA-F]{6}$/;

function loadPalette(): Palette {
  return JSON.parse(readFileSync(PALETTE_PATH, "utf-8")) as Palette;
}

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (name === "node_modules") return [];
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

describe("Feature 26: palette.json is the source of truth for road styles", () => {
  it("palette.json exists at services/map/style/palette.json (Feature 25)", () => {
    expect(existsSync(PALETTE_PATH)).toBe(true);
  });

  it("defines exactly the four road conditions from the README", () => {
    const ids = loadPalette().road_conditions.map((r) => r.id);
    expect(ids.sort()).toEqual(Object.keys(EXPECTED_ROAD_PATTERNS).sort());
  });

  for (const [id, pattern] of Object.entries(EXPECTED_ROAD_PATTERNS)) {
    it(`road condition "${id}" uses a "${pattern}" line with a valid colour and width >= 3px`, () => {
      const road = loadPalette().road_conditions.find((r) => r.id === id);
      expect(road).toBeDefined();
      expect(road!.pattern).toBe(pattern);
      expect(road!.stroke).toMatch(HEX);
      expect(road!.width).toBeGreaterThanOrEqual(3);
    });
  }

  it("dashed and dotted roads define a dash array", () => {
    const roads = loadPalette().road_conditions;
    for (const id of ["degraded", "unpaved"]) {
      const dash = roads.find((r) => r.id === id)!.dash;
      expect(Array.isArray(dash) && dash.length >= 2).toBe(true);
    }
  });
});

describe("Feature 26: road conditions stay distinguishable (accessibility)", () => {
  it("every road condition has a different pattern, not only a different colour", () => {
    const patterns = loadPalette().road_conditions.map((r) => r.pattern);
    expect(new Set(patterns).size).toBe(patterns.length);
  });

  it("every road condition has a different stroke colour", () => {
    const strokes = loadPalette().road_conditions.map((r) =>
      r.stroke.toLowerCase(),
    );
    expect(new Set(strokes).size).toBe(strokes.length);
  });

  it("road colours never reuse a waste-amount (marker fill) colour", () => {
    const palette = loadPalette();
    const fills = new Set(palette.amount_buckets.map((b) => b.fill.toLowerCase()));
    for (const road of palette.road_conditions) {
      expect(fills.has(road.stroke.toLowerCase())).toBe(false);
    }
  });
});

describe("Feature 26: no hard-coded palette colours in components", () => {
  it("no palette hex value appears in frontend/dashboard/src", () => {
    // Rule: CONTRIBUTING "never hard-code hex values in components".
    if (!existsSync(DASHBOARD_SRC)) {
      // The dashboard source does not exist yet; this check runs once it does.
      return;
    }
    const paletteHexes = new Set(
      (readFileSync(PALETTE_PATH, "utf-8").match(/#[0-9a-fA-F]{6}\b/g) ?? []).map(
        (h) => h.toLowerCase(),
      ),
    );
    const offenders: string[] = [];
    for (const file of walk(DASHBOARD_SRC)) {
      if (!/\.(ts|tsx|css|js|jsx)$/.test(file)) continue;
      const text = readFileSync(file, "utf-8").toLowerCase();
      for (const hex of paletteHexes) {
        if (text.includes(hex)) offenders.push(`${file}: ${hex}`);
      }
    }
    expect(offenders).toEqual([]);
  });
});

// The tests below need the legend component / road layer from the Feature 26
// IMP (branch feat/obj2/road-legend). Fill in real imports and selectors from
// that code. Do not guess names.
describe("Feature 26: road layer rendering (needs IMP code)", () => {
  it.todo("each road condition is drawn with the pattern and colour from palette.json");
  it.todo("impassable roads render a cross-hatch overlay");
});

describe("Feature 26: legend (needs IMP code)", () => {
  it.todo("legend is rendered on the map view");
  it.todo("legend lists every amount bucket without hovering");
  it.todo("legend lists all four road conditions without hovering");
  it.todo("legend swatches use colours loaded from palette.json");
  it.todo("legend still renders after zoom and after a filter is applied");
  it.todo("legend remains visible when there are zero waste reports");
});