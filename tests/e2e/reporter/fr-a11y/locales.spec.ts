import { test, expect } from "@playwright/test";
import { existsSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

// Feature 44 TEST (Objective 1): the en and fr translation packs must match
// the TranslationBundle schema in docs/api/reporter-pwa.yaml, and must have
// exactly the same keys so no label is ever missing when the user switches
// language (FR-REP-091 and NFR-REP-046 in
// docs/requirements/citizen-field-agent-app.md). Text labels for every
// amount_bucket are also what lets colour never be the only signal (README,
// "Redundant encoding for accessibility").

// REPORTER_PUBLIC_DIR lets the tests read a fixture instead (see README, "Test data").
const PUBLIC_DIR = process.env.REPORTER_PUBLIC_DIR
  ? resolve(process.env.REPORTER_PUBLIC_DIR)
  : resolve(__dirname, "../../../../frontend/reporter/public");
const LOCALES_DIR = resolve(PUBLIC_DIR, "locales");
const LANGUAGES = ["en", "fr"] as const;

type Bundle = Record<string, Record<string, unknown>>;

// Required keys per section, copied from TranslationBundle in the contract.
const REQUIRED: Record<string, string[]> = {
  meta: ["lang", "version"],
  form: ["title", "amount_bucket", "waste_type", "description", "use_my_location", "drop_pin", "submit"],
  amount_bucket: ["empty", "low", "moderate", "high", "overflow"],
  waste_type: ["household", "plastic", "organic", "construction", "electronic", "hazardous", "mixed", "other"],
  location_source: ["gps", "manual_pin"],
  errors: [
    "VALIDATION_ERROR",
    "UNAUTHORIZED",
    "RATE_LIMITED",
    "UPSTREAM_UNAVAILABLE",
    "INTERNAL_ERROR",
    "required",
    "invalid_enum",
    "out_of_range",
    "too_long",
    "in_future",
    "invalid_format",
  ],
  sync: ["offline", "queued", "syncing", "synced", "failed"],
};

function localePath(lng: string): string {
  return join(LOCALES_DIR, `${lng}.json`);
}

function readBundle(lng: string): Bundle {
  return JSON.parse(readFileSync(localePath(lng), "utf8")) as Bundle;
}

// Every "section.key" path in a bundle, e.g. "form.submit".
function keyPaths(bundle: Bundle): string[] {
  return Object.entries(bundle)
    .flatMap(([section, values]) => Object.keys(values ?? {}).map((key) => `${section}.${key}`))
    .sort();
}

test.describe("Feature 44 - translation packs (contract: docs/api/reporter-pwa.yaml)", () => {
  for (const lng of LANGUAGES) {
    test(`${lng}.json exists and is valid JSON`, () => {
      expect(existsSync(localePath(lng)), `missing ${localePath(lng)}`).toBe(true);
      expect(() => readBundle(lng)).not.toThrow();
    });

    test(`${lng}.json has every required section and key`, () => {
      const bundle = readBundle(lng);
      for (const [section, keys] of Object.entries(REQUIRED)) {
        expect(bundle, `${lng}.json is missing section "${section}"`).toHaveProperty(section);
        for (const key of keys) {
          expect(bundle[section], `${lng}.json is missing "${section}.${key}"`).toHaveProperty(key);
        }
      }
    });

    test(`${lng}.json meta says lang "${lng}" and version >= 1`, () => {
      const { meta } = readBundle(lng);
      expect(meta.lang).toBe(lng);
      expect(Number.isInteger(meta.version) && (meta.version as number) >= 1).toBe(true);
    });

    test(`${lng}.json has no empty labels`, () => {
      const bundle = readBundle(lng);
      for (const [section, values] of Object.entries(bundle)) {
        if (section === "meta") continue;
        for (const [key, value] of Object.entries(values)) {
          expect(typeof value === "string" && value.trim().length > 0, `${lng}.json: "${section}.${key}" is empty`).toBe(true);
        }
      }
    });
  }

  test("en.json and fr.json have exactly the same keys", () => {
    expect(keyPaths(readBundle("fr"))).toEqual(keyPaths(readBundle("en")));
  });
});
