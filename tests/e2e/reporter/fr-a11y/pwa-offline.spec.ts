import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// Feature 44 TEST (Objective 1): the Reporter must keep working offline.
// Rules come from docs/api/reporter-pwa.yaml (#126): /sw.js pre-caches the
// app shell and the translation packs; offline, a page that is not in the
// cache gets the service worker's own fallback answer (`/offline.html` in the
// contract: text "You are offline. / Vous êtes hors ligne.", status 200 or
// 503) instead of a browser error; and no /v1/api/ response (reports
// included) is ever cached. Agreed with Feature 43 TEST in #137: the "cold start with no
// network" check lives here.
//
// Like a11y.spec.ts, these tests need the running app and are skipped until
// REPORTER_URL is set (see README.md).

const BASE_URL = process.env.REPORTER_URL;
const FORM_PATH = process.env.REPORTER_FORM_PATH ?? "/report"; // confirmed by Feature 44 IMP in #102
// REPORTER_PUBLIC_DIR lets the tests read a fixture instead (see README, "Test data").
const PUBLIC_DIR = process.env.REPORTER_PUBLIC_DIR
  ? resolve(process.env.REPORTER_PUBLIC_DIR)
  : resolve(__dirname, "../../../../frontend/reporter/public");
const LOCALES_DIR = resolve(PUBLIC_DIR, "locales");
const REPORTS_API = "/v1/api/locations/reports";

test.skip(!BASE_URL, "REPORTER_URL is not set: the Reporter app cannot be served yet (Feature 43 form not merged).");

function url(path: string): string {
  return new URL(path, BASE_URL).toString();
}

function submitLabel(lng: string): string {
  const bundle = JSON.parse(readFileSync(resolve(LOCALES_DIR, `${lng}.json`), "utf8"));
  return bundle.form.submit as string;
}

// First visit: open the form online, wait for the service worker to become
// active, then reload so it controls the page and caches what the page loads.
async function firstVisit(page: Page): Promise<void> {
  await page.goto(url(FORM_PATH));
  const status = await page.evaluate(async () => {
    if (!("serviceWorker" in navigator)) return "this browser has no service worker support";
    const timeout = new Promise<null>((done) => setTimeout(() => done(null), 10_000));
    const ready = await Promise.race([navigator.serviceWorker.ready, timeout]);
    return ready ? "active" : "no service worker became active within 10 s";
  });
  expect(status, "is /sw.js registered, and does its install succeed (every pre-cached file must exist)?").toBe("active");
  await page.reload();
  await expect
    .poll(() => page.evaluate(() => navigator.serviceWorker.controller !== null), {
      message: "the service worker does not control the form page",
    })
    .toBe(true);
}

test.describe("Feature 44 - offline PWA (service worker)", () => {
  test("the service worker installs and controls the form page", async ({ page }) => {
    await firstVisit(page);
  });

  test("cold start with no network: the form opens with its translated labels", async ({ page, context }) => {
    await firstVisit(page);
    await context.setOffline(true);
    const fresh = await context.newPage();
    const response = await fresh.goto(url(FORM_PATH)).catch(() => null);
    expect(response, "the form page could not be opened offline").not.toBeNull();
    await expect(fresh.getByRole("button", { name: submitLabel("en") })).toBeVisible();
  });

  test("offline, an uncached page gets the offline message, not a browser error", async ({ page, context }) => {
    await firstVisit(page);
    await context.setOffline(true);
    const fresh = await context.newPage();
    const response = await fresh.goto(url(`/not-cached-${Date.now()}`)).catch(() => null);
    expect(response, "offline navigation to an uncached page failed with a browser error").not.toBeNull();
    expect([200, 503], "the offline fallback must answer 200 or 503 (contract /offline.html)").toContain(response!.status());
    const text = await fresh.locator("body").innerText();
    expect(text, "the offline fallback does not tell the user they are offline").toMatch(/offline|hors ligne/i);
  });

  test("report API calls are never stored in the cache", async ({ page }) => {
    await firstVisit(page);
    const cachedReports = await page.evaluate(async (api) => {
      await fetch(api).catch(() => undefined);
      await fetch(api, { method: "POST", body: "{}", headers: { "Content-Type": "application/json" } }).catch(() => undefined);
      await new Promise((done) => setTimeout(done, 500));
      const found: string[] = [];
      for (const name of await caches.keys()) {
        const cache = await caches.open(name);
        for (const request of await cache.keys()) {
          if (new URL(request.url).pathname.startsWith("/v1/api/")) found.push(`${name}: ${request.url}`);
        }
      }
      return found;
    }, REPORTS_API);
    expect(cachedReports, "API responses were cached (tenant data could stay on a shared phone)").toEqual([]);
  });
});
