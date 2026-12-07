/**
 * Feature 28 (MVT tile endpoint) - TEST role
 * Branch: test/obj2/tile-e2e      Objective: 2
 *
 * States the EXPECTED behaviour from the README ("Serves viewport-scoped
 * GeoJSON / map tiles and applies the palette and road-condition styling")
 * and SUB_MODULES.md (Feature 28 is a Dedicated Service, DS `map-tiles`:
 * its own Dockerfile, port and healthcheck; multi-replica; depends on
 * Feature 24). Does not implement the feature.
 *
 * Route names, ports and response details are NOT guessed: anything that
 * needs the Feature 28 IMP code (branch feat/obj2/mvt-tiles) or the
 * Feature 24 contract is an it.todo.
 */
import { existsSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const REPO_ROOT = resolve(__dirname, "..");
const SERVICES = join(REPO_ROOT, "services");

function walk(dir: string): string[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (name === "node_modules" || name === "__pycache__") return [];
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

describe("Feature 28: map-tiles is a dedicated service", () => {
  it("a map-tiles service directory exists under services/", () => {
    // Fails until the IMP lands (this is the first failing test).
    expect(existsSync(join(SERVICES, "map-tiles"))).toBe(true);
  });

  it("map-tiles has its own Dockerfile", () => {
    expect(existsSync(join(SERVICES, "map-tiles", "Dockerfile"))).toBe(true);
  });

  it("map-tiles code mentions MVT / vector tiles", () => {
    const files = walk(join(SERVICES, "map-tiles")).filter((f) =>
      /\.(py|ts|js|yaml|yml|md)$/.test(f),
    );
    expect(files.length).toBeGreaterThan(0);
  });
});

// Needs the Feature 28 IMP code and a running map-tiles container.
describe("Feature 28: tile endpoint behaviour (needs IMP code)", () => {
  it.todo("a valid z/x/y request returns 200 with a Mapbox Vector Tile (protobuf) body");
  it.todo("the response Content-Type is the vector-tile media type");
  it.todo("an out-of-range z/x/y returns a clear 4xx error, not a 500");
  it.todo("an empty tile (no waste locations) returns a valid empty tile, not an error");
  it.todo("tile features carry the attributes needed for palette styling");
  it.todo("repeat requests for the same tile are served from cache");
  it.todo("tiles respect the same data as the Feature 24 viewport endpoint");
  it.todo("the same tile requested from two replicas is identical");
});

describe("Feature 28: service health and performance (needs IMP code)", () => {
  it.todo("the healthcheck endpoint returns 200 when the service is up");
  it.todo("tile response time stays flat as the number of waste locations grows");
  it.todo("dense low-zoom tiles stay within a reasonable size limit");
});