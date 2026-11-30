import { test, expect } from "@playwright/test";
import { existsSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

// Feature 44 TEST (Objective 1): the web app manifest must match the
// WebAppManifest schema in docs/api/reporter-pwa.yaml, so that the Reporter
// app can be installed and opens full-screen (NFR-REP-051 in
// docs/requirements/citizen-field-agent-app.md).

const PUBLIC_DIR = resolve(__dirname, "../../../../frontend/reporter/public");
const MANIFEST_PATH = join(PUBLIC_DIR, "manifest.webmanifest");
const HEX_COLOUR = /^#[0-9A-Fa-f]{6}$/;

type ManifestIcon = { src?: string; sizes?: string; type?: string; purpose?: string };
type Manifest = Record<string, unknown> & { icons?: ManifestIcon[] };

function readManifest(): Manifest {
  return JSON.parse(readFileSync(MANIFEST_PATH, "utf8")) as Manifest;
}

function iconPath(icon: ManifestIcon): string {
  return join(PUBLIC_DIR, (icon.src ?? "").replace(/^\//, ""));
}

// A PNG file stores its width and height in bytes 16-23 (IHDR chunk).
function pngSize(file: string): string {
  const bytes = readFileSync(file);
  const signature = bytes.subarray(0, 8).toString("hex");
  if (signature !== "89504e470d0a1a0a") return "not a PNG file";
  return `${bytes.readUInt32BE(16)}x${bytes.readUInt32BE(20)}`;
}

test.describe("Feature 44 - PWA manifest (contract: docs/api/reporter-pwa.yaml)", () => {
  test("manifest file exists and is valid JSON", () => {
    expect(existsSync(MANIFEST_PATH), `missing ${MANIFEST_PATH}`).toBe(true);
    expect(() => readManifest()).not.toThrow();
  });

  test("has every required field: name, short_name, start_url, display, icons", () => {
    const manifest = readManifest();
    for (const field of ["name", "short_name", "start_url", "display", "icons"]) {
      expect(manifest, `manifest is missing required field "${field}"`).toHaveProperty(field);
    }
  });

  test("short_name fits on a home screen (12 characters max)", () => {
    const { short_name } = readManifest();
    expect(typeof short_name).toBe("string");
    expect((short_name as string).length).toBeLessThanOrEqual(12);
  });

  test("display mode is one the contract allows", () => {
    expect(["standalone", "fullscreen", "minimal-ui", "browser"]).toContain(readManifest().display);
  });

  test("optional colours and language, when present, have valid values", () => {
    const { theme_color, background_color, lang } = readManifest();
    if (theme_color !== undefined) expect(theme_color).toMatch(HEX_COLOUR);
    if (background_color !== undefined) expect(background_color).toMatch(HEX_COLOUR);
    if (lang !== undefined) expect(["en", "fr"]).toContain(lang);
  });

  test("declares at least a 192x192 and a 512x512 icon, one of them maskable", () => {
    const icons = readManifest().icons ?? [];
    expect(icons.length, "icons needs at least 2 entries").toBeGreaterThanOrEqual(2);

    for (const icon of icons) {
      expect(icon.src, "every icon needs src").toBeTruthy();
      expect(icon.sizes, "every icon needs sizes").toBeTruthy();
      expect(icon.type, "every icon needs type").toBeTruthy();
      if (icon.purpose !== undefined) {
        expect(["any", "maskable"]).toContain(icon.purpose);
      }
    }

    const sizes = icons.map((icon) => icon.sizes);
    expect(sizes).toContain("192x192");
    expect(sizes).toContain("512x512");
    expect(icons.some((icon) => icon.purpose === "maskable"), "no maskable icon").toBe(true);
  });

  test("every icon file exists in public/ and really has the size it declares", () => {
    const icons = readManifest().icons ?? [];
    expect(icons.length, "no icons declared").toBeGreaterThan(0);
    for (const icon of icons) {
      const file = iconPath(icon);
      expect(existsSync(file), `icon file not found: ${icon.src}`).toBe(true);
      if (icon.type === "image/png") {
        expect(pngSize(file), `${icon.src} does not match sizes "${icon.sizes}"`).toBe(icon.sizes);
      }
    }
  });
});
