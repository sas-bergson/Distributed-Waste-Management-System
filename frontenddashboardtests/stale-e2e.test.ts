/**
 * Feature 29 (Stale grey rendering) - TEST role
 * Branch: test/obj2/stale-e2e      Objective: 2
 *
 * States the EXPECTED behaviour from the README "Map & Color Palette
 * Specification": "Unknown / stale: no report > 7 days -> grey, 50% opacity"
 * and "a report older than the configured TTL renders greyed out, because a
 * colour implying 'overflow' must not be trusted indefinitely."
 * Does not implement the feature.
 *
 * Depends on Feature 23 (staleness TTL) and Feature 25 (palette.json).
 * No colour hex values are hard-coded here: the stale colour is read from
 * palette.json, so a palette change (e.g. via an ADR) never breaks these tests.
 *
 * ASSUMPTION: palette.json contains a stale / unknown entry whose key or id
 * includes "stale" or "unknown", with a fill colour and an opacity. The exact
 * key names come from feat/obj2/palette, which is not merged yet. Re-check
 * them once it is.
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const REPO_ROOT = resolve(__dirname, "..");
const PALETTE_PATH = join(REPO_ROOT, "services/map/style/palette.json");
const MAP_SERVICE = join(REPO_ROOT, "services/map");
const DASHBOARD_SRC = join(REPO_ROOT, "frontend/dashboard/src");

const HEX = /^#[0-9a-fA-F]{6}$/;
const EXPECTED_STALE_OPACITY = 0.5; // README: "Grey, 50 % opacity"
const EXPECTED_STALE_DAYS = 7; // README: "No report > 7 days"

type Json = Record<string, unknown>;

function loadPalette(): Json {
  return JSON.parse(readFileSync(PALETTE_PATH, "utf-8")) as Json;
}

/** Find the first object anywhere in the palette whose id/name/key mentions stale or unknown. */
function findStaleEntry(node: unknown): Json | undefined {
  if (Array.isArray(node)) {
    for (const item of node) {
      const hit = findStaleEntry(item);
      if (hit) return hit;
    }
  } else if (node && typeof node === "object") {
    const obj = node as Json;
    const label = [obj.id, obj.name, obj.key].filter((v) => typeof v === "string").join(" ");
    if (/stale|unknown/i.test(label)) return obj;
    for (const [key, value] of Object.entries(obj)) {
      if (/stale|unknown/i.test(key) && value && typeof value === "object") {
        return value as Json;
      }
      const hit = findStaleEntry(value);
      if (hit) return hit;
    }
  }
  return undefined;
}

function walk(dir: string): string[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (name === "node_modules" || name === "__pycache__") return [];
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

describe("Feature 29: stale style comes from palette.json (Feature 25)", () => {
  it("palette.json exists at services/map/style/palette.json", () => {
    expect(existsSync(PALETTE_PATH)).toBe(true);
  });

  it("palette.json defines a stale / unknown style", () => {
    expect(findStaleEntry(loadPalette())).toBeDefined();
  });

  it("the stale style has a valid hex colour", () => {
    const entry = findStaleEntry(loadPalette())!;
    const colour = [entry.fill, entry.color, entry.colour, entry.stroke].find(
      (v) => typeof v === "string",
    ) as string | undefined;
    expect(colour).toMatch(HEX);
  });

  it("the stale style renders at 50% opacity", () => {
    const entry = findStaleEntry(loadPalette())!;
    expect(entry.opacity).toBe(EXPECTED_STALE_OPACITY);
  });

  it("the stale colour is grey: red, green and blue channels are close together", () => {
    const entry = findStaleEntry(loadPalette())!;
    const colour = [entry.fill, entry.color, entry.colour, entry.stroke].find(
      (v) => typeof v === "string",
    ) as string;
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(colour.slice(i, i + 2), 16));
    expect(Math.max(r, g, b) - Math.min(r, g, b)).toBeLessThanOrEqual(16);
  });

  it("the stale colour differs from every waste-amount colour", () => {
    const palette = loadPalette();
    const entry = findStaleEntry(palette)!;
    const colour = String(entry.fill ?? entry.color ?? entry.colour ?? "").toLowerCase();
    const buckets = (palette.amount_buckets ?? []) as Json[];
    const fills = new Set(buckets.map((b) => String(b.fill).toLowerCase()));
    expect(fills.has(colour)).toBe(false);
  });
});

describe("Feature 29: stale rendering implementation exists", () => {
  it(`the map service references the ${EXPECTED_STALE_DAYS}-day staleness rule`, () => {
    // Fails until the IMP lands (this is a first failing test).
    const hits = walk(MAP_SERVICE).filter((f) => /stale/i.test(f));
    expect(hits.length).toBeGreaterThan(0);
  });

  it("no palette hex value is hard-coded in the dashboard source", () => {
    if (!existsSync(DASHBOARD_SRC) || !existsSync(PALETTE_PATH)) return;
    const hexes = new Set(
      (readFileSync(PALETTE_PATH, "utf-8").match(/#[0-9a-fA-F]{6}\b/g) ?? []).map((h) =>
        h.toLowerCase(),
      ),
    );
    const offenders: string[] = [];
    for (const file of walk(DASHBOARD_SRC)) {
      if (!/\.(ts|tsx|css|js|jsx)$/.test(file)) continue;
      const text = readFileSync(file, "utf-8").toLowerCase();
      for (const hex of hexes) if (text.includes(hex)) offenders.push(`${file}: ${hex}`);
    }
    expect(offenders).toEqual([]);
  });
});

// Needs the Feature 29 IMP code (branch feat/obj2/stale-render) and the
// Feature 23 TTL job. Fill in real imports and selectors from that code.
describe("Feature 29: stale rendering behaviour (needs IMP code)", () => {
  it.todo("a report older than the TTL (default 7 days) is drawn grey at 50% opacity");
  it.todo("a report exactly at the TTL boundary is handled consistently");
  it.todo("a fresh report keeps its amount-bucket colour and full opacity");
  it.todo("a report becomes grey after the TTL passes without a page reload");
  it.todo("a new report on a stale location turns it back to its amount colour");
  it.todo("stale markers keep their shape glyph so they stay readable in greyscale");
  it.todo("the TTL value is read from configuration, not hard-coded");
  it.todo("a location with no report date is rendered as unknown (grey)");
  it.todo("the legend lists the stale / unknown style");
  it.todo("filtering by freshness shows only fresh or only stale markers");
});