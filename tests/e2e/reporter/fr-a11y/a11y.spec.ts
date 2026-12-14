import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// Feature 44 TEST (Objective 1): WCAG 2.2 AA checks on the Reporter form.
// Rules come from docs/api/reporter-pwa.yaml ("Accessibilité") and
// docs/requirements/citizen-field-agent-app.md (NFR-REP-040, 043, 045, 050).
//
// These tests open the running app in a browser. Start the Reporter app
// (e.g. `pnpm dev` in frontend/reporter, http://localhost:5173 per the
// contract) and run: REPORTER_URL=http://localhost:5173 pnpm test
// Until the Feature 43 form can be served, they are skipped.

const BASE_URL = process.env.REPORTER_URL;
const FORM_PATH = process.env.REPORTER_FORM_PATH ?? "/report"; // to confirm with Feature 43 IMP
// REPORTER_PUBLIC_DIR lets the tests read a fixture instead (see README, "Test data").
const PUBLIC_DIR = process.env.REPORTER_PUBLIC_DIR
  ? resolve(process.env.REPORTER_PUBLIC_DIR)
  : resolve(__dirname, "../../../../frontend/reporter/public");
const LOCALES_DIR = resolve(PUBLIC_DIR, "locales");
const LANGUAGES = ["en", "fr"] as const;
const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

test.skip(!BASE_URL, "REPORTER_URL is not set: the Reporter app cannot be served yet (Feature 43 form not merged).");

function submitLabel(lng: string): string {
  const bundle = JSON.parse(readFileSync(resolve(LOCALES_DIR, `${lng}.json`), "utf8"));
  return bundle.form.submit as string;
}

// Opens the form and selects the language with the en/fr selector.
async function openForm(page: Page, lng: string): Promise<void> {
  await page.goto(new URL(FORM_PATH, BASE_URL).toString());
  if (lng !== "en") {
    await page.getByLabel(/language|langue/i).selectOption(lng);
  }
  await expect(page.locator("html")).toHaveAttribute("lang", lng);
}

for (const lng of LANGUAGES) {
  test.describe(`Feature 44 - accessibility of the report form (${lng})`, () => {
    test("axe finds no WCAG 2.2 level A/AA violation", async ({ page }) => {
      await openForm(page, lng);
      const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
      const violations = results.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length} element(s))`);
      expect(violations).toEqual([]);
    });

    test("every form field has a visible label linked to it", async ({ page }) => {
      await openForm(page, lng);
      const unlabelled = await page.evaluate(() => {
        const isVisible = (el: Element) => {
          const box = el.getBoundingClientRect();
          return box.width > 0 && box.height > 0 && getComputedStyle(el).visibility !== "hidden";
        };
        const fields = Array.from(document.querySelectorAll("input, select, textarea")).filter(
          (el) => !["hidden", "submit", "button", "reset"].includes((el as HTMLInputElement).type) && isVisible(el),
        ) as Array<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>;
        return fields
          .filter((field) => {
            const viaLabel = Array.from(field.labels ?? []).some((label) => isVisible(label) && label.textContent?.trim());
            const ids = (field.getAttribute("aria-labelledby") ?? "").split(/\s+/).filter(Boolean);
            const viaLabelledBy = ids.some((id) => {
              const el = document.getElementById(id);
              return el !== null && isVisible(el) && el.textContent?.trim();
            });
            return !viaLabel && !viaLabelledBy;
          })
          .map((field) => field.outerHTML.slice(0, 80));
      });
      expect(unlabelled, "fields without a visible linked label").toEqual([]);
    });
  });
}

test.describe("Feature 44 - accessibility of the report form (behaviour)", () => {
  test("every touch target is at least 24x24 CSS px (WCAG 2.5.8)", async ({ page }) => {
    await openForm(page, "en");
    const tooSmall = await page.evaluate(() => {
      const targets = document.querySelectorAll("button, a[href], select, textarea, input:not([type=hidden]), [role=button]");
      return Array.from(targets)
        .map((el) => {
          // A checkbox or radio is clicked through its label too, so measure that.
          const input = el as HTMLInputElement;
          const label = ["checkbox", "radio"].includes(input.type) ? input.labels?.[0] : undefined;
          const box = (label ?? el).getBoundingClientRect();
          return { html: el.outerHTML.slice(0, 80), width: box.width, height: box.height };
        })
        .filter((t) => t.width > 0 && t.height > 0 && (t.width < 24 || t.height < 24));
    });
    expect(tooSmall).toEqual([]);
  });

  test("the whole form works with the keyboard and focus is always visible", async ({ page }) => {
    await openForm(page, "en");
    const submit = submitLabel("en");
    const visited = new Set<string>();
    let reachedSubmit = false;
    for (let i = 0; i < 60 && !reachedSubmit; i++) {
      await page.keyboard.press("Tab");
      const focused = await page.evaluate(() => {
        const el = document.activeElement as HTMLElement | null;
        if (!el || el === document.body) return null;
        const style = getComputedStyle(el);
        const outline = style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0;
        return { html: el.outerHTML.slice(0, 80), text: el.textContent?.trim() ?? "", visible: outline || style.boxShadow !== "none" };
      });
      if (!focused) continue;
      expect(focused.visible, `no visible focus on ${focused.html}`).toBe(true);
      visited.add(focused.html);
      reachedSubmit = focused.text === submit;
    }
    expect(reachedSubmit, `Tab never reached the "${submit}" button`).toBe(true);
    expect(visited.size, "focus is stuck on one element (keyboard trap)").toBeGreaterThan(1);
  });

  test("sending an empty form marks the fields invalid and links the error text", async ({ page }) => {
    await openForm(page, "en");
    await page.getByRole("button", { name: submitLabel("en") }).click();
    const invalid = page.locator('[aria-invalid="true"]');
    await expect(invalid.first()).toBeVisible();
    for (const field of await invalid.all()) {
      const ids = ((await field.getAttribute("aria-describedby")) ?? "").split(/\s+/).filter(Boolean);
      expect(ids.length, "invalid field has no aria-describedby").toBeGreaterThan(0);
      await expect(page.locator(`[id="${ids[0]}"]`)).not.toBeEmpty();
    }
  });

  test("status messages have a live region for screen readers", async ({ page }) => {
    await openForm(page, "en");
    const live = page.locator('[aria-live="polite"], [aria-live="assertive"], [role="status"], [role="alert"]');
    expect(await live.count(), "no aria-live / status region on the form").toBeGreaterThan(0);
  });

  test("the form fits a 320 px wide screen without sideways scrolling (NFR-REP-050)", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await openForm(page, "en");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });

  test("the chosen language is kept after a reload and sets <html lang>", async ({ page }) => {
    await openForm(page, "fr");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("lang", "fr");
  });
});
