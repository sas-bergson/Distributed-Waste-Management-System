# Feature 44 TEST: PWA, i18n and accessibility (Objective 1)

| | |
|---|---|
| **Author** | Ngwese Amande Ebwe Fidel (GitHub: `Ngwese147`), matricule 20261685 |
| **Group / feature / role** | Group 9 Reporter frontend, Feature 44, TEST |
| **Claim** | issue #39 |
| **Feature 44 team** | IMP: Odile-hol (#41) · DOC: Izuchukwu271 (#40) · TEST: Ngwese147 (#39) |
| **Contract under test** | `docs/api/reporter-pwa.yaml` by Feature 44 IMP (first published in #73; to be re-submitted on `feat/obj1/fr-pwa` after the 1 Dec reset) |
| **Requirements** | `docs/requirements/citizen-field-agent-app.md` (first published in #7): FR-REP-091, NFR-REP-040, 043, 045, 046, 050, 051 |
| **Code under test** | `frontend/reporter/` |

## How to run

```bash
cd tests/e2e/reporter/fr-a11y
pnpm install
pnpm test                      # file checks; browser checks are skipped
```

Browser checks (once the Reporter app can be served):

```bash
pnpm exec playwright install chromium
# start the app first, e.g. in frontend/reporter: pnpm dev  (http://localhost:5173)
REPORTER_URL=http://localhost:5173 pnpm test
# optional: REPORTER_FORM_PATH=/report (default; to confirm with Feature 43 IMP)
```

No Docker is needed.

Every run also saves a report (both folders are ignored by git): `playwright-report/index.html` to open in a browser (`pnpm exec playwright show-report`) and `test-results/junit.xml` for CI.

## For the IMP: what your code must do to pass

A checklist of what these tests check, so Feature 44 IMP (and Feature 43 IMP for the form) can build against it. When you finish, tell me in #102 and I run the tests against your branch: each failing test names the item below that is missing.

### Files in `frontend/reporter/public/`

- [ ] `manifest.webmanifest`: valid JSON with `name`, `short_name` (12 characters max), `start_url`, `display` (`standalone`, `fullscreen`, `minimal-ui` or `browser`) and `icons`
- [ ] Optional `theme_color` / `background_color` as `#RRGGBB`, optional `lang` as `en` or `fr`
- [ ] Icons: at least one `192x192` and one `512x512`, at least one with `"purpose": "maskable"`; each has `src`, `sizes`, `type`
- [ ] Each icon is real: a file that exists in `public/`, or a `data:` URI whose type equals `type`; a PNG really has the size in `sizes`; an SVG really contains `<svg`
- [ ] `locales/en.json` and `locales/fr.json`: every section and key of `TranslationBundle` in the contract (`meta`, `form`, `amount_bucket`, `waste_type`, `location_source`, `errors`, `sync`)
- [ ] `meta.lang` is the file's language, `meta.version` is a whole number of 1 or more
- [ ] No empty label, and `en.json` and `fr.json` have exactly the same keys
- [ ] `sw.js` installs: every file it pre-caches must exist

### The running form (opened at `/report`)

- [ ] A language selector whose label contains "Language" or "Langue", with options `en` and `fr`; choosing one sets `<html lang>` and is kept after a reload
- [ ] The submit button's text is `form.submit` from the locale file
- [ ] axe finds no WCAG 2.2 A/AA violation, in English and in French (this includes contrast 4.5:1 for text, 3:1 for large text)
- [ ] Every visible field has a visible label linked to it (`<label for>` or `aria-labelledby`)
- [ ] Every button, link and field is at least 24 × 24 px
- [ ] Tab reaches every control and the submit button, with a visible focus (outline or shadow) on each
- [ ] Submitting the empty form sets `aria-invalid="true"` on the wrong fields, each with `aria-describedby` pointing to its error text
- [ ] A live region exists (`aria-live`, `role="status"` or `role="alert"`) for status messages
- [ ] No sideways scrolling on a 320 px wide screen
- [ ] The service worker controls `/report` after the first visit; with no network the form still opens with its labels
- [ ] Offline, a page that is not cached gets the service worker's fallback (status 200 or 503, text saying the user is offline, e.g. "You are offline. / Vous êtes hors ligne."), not a browser error
- [ ] No `/v1/api/` response (reports included) is stored in the cache

If a name above does not suit your design (form path, selector label, button text), tell me in #102 and I change the test; don't work around it.

## What is tested

Tests are written **before** the feature is finished (TEST role: "failing tests against the spec before the IMP delivers"), so they fail at first. They must pass once Feature 43 and Feature 44 IMP deliver.

| File | Checks | Rule | Status on `test/obj1/fr-a11y` (1 Dec) |
|---|---|---|---|
| `manifest.spec.ts` | Required fields, `short_name` ≤ 12, allowed `display`, valid colours/`lang` when present, 192×192 + 512×512 icons with one `maskable`, every icon (file in `public/` or `data:` URI) is a real image of its declared `type`, and PNGs **really have the declared size** | `WebAppManifest` schema, NFR-REP-051 | **Fails**: no `manifest.webmanifest` yet (removed by the 1 Dec reset) |
| `locales.spec.ts` | `public/locales/en.json` and `fr.json` exist, contain every `TranslationBundle` key, `meta.lang` matches the file, no empty labels, `en` and `fr` have the same keys | `TranslationBundle` schema, FR-REP-091, NFR-REP-046 | **Fails**: packs not added yet |
| `a11y.spec.ts` | In `en` and `fr`: **axe WCAG 2.2 A/AA scan with zero violations** (includes contrast 4.5:1 / 3:1), every field has a visible linked label. Also: touch targets ≥ 24×24 px, full keyboard use with visible focus, empty submit sets `aria-invalid` + `aria-describedby`, `aria-live` status region, no sideways scrolling at 320 px, language kept after reload and `<html lang>` follows it | Contract "Accessibilité", NFR-REP-040, 043, 045, 050 | **Skipped**: Feature 43 form not merged, app cannot be served |
| `pwa-offline.spec.ts` | The service worker installs and controls the form page; **cold start with no network** opens the form with its translated labels (agreed with Feature 43 TEST in #137); offline, an uncached page gets the offline message (contract `/offline.html`: 200 or 503) instead of a browser error; no `/v1/api/` response is ever cached | Contract `/sw.js` and `/offline.html` (#126) | **Skipped**: needs the served app |

### Test data: checking the tests themselves (`fixtures/`)

To show that the tests pass on a correct app and catch real bugs, `fixtures/` holds small sample apps with **known** results. Anyone can rerun them:

```bash
# file checks against a fixture
REPORTER_PUBLIC_DIR=fixtures/good pnpm test manifest.spec.ts locales.spec.ts
# browser checks: serve a fixture, then point the tests at it
pnpm serve:fixture fixtures/good 4173          # in a second terminal
REPORTER_PUBLIC_DIR=fixtures/good REPORTER_URL=http://localhost:4173 pnpm test
```

`REPORTER_PUBLIC_DIR` (default `frontend/reporter/public`) tells the tests where to read the manifest and locale files. `fixtures/serve.mjs` serves a fixture as the app (`/` and `/report` give `report.html`) and answers `/v1/api/...` with a fake report API that stores nothing. A broken fixture holds only the files it changes; every other file is taken from `good/`.

| Fixture | Structure | Known bugs | Expected result (checked 8 Dec) |
|---|---|---|---|
| `good/` | `manifest.webmanifest` (SVG `data:` icons 192/512, one `maskable`), `locales/en.json` + `fr.json` (every `TranslationBundle` key), `report.html` (accessible form with en/fr selector), `sw.js`, `offline.html` | none | **30/30 passed** |
| `broken-files/` | `manifest.webmanifest`, `locales/en.json`, `locales/fr.json` (file checks only) | `short_name` of 19 characters; the "512x512" icon is a 100×100 PNG; `en.json` has an empty `form.submit`; `fr.json` lacks `sync.failed` | **5 failed, 11 passed**: short_name, real image size, en empty label, fr required keys, same keys |
| `broken-a11y/` | `report.html` (bugs marked `bug:` in the file) | amber `#F9A825` text, unlabelled description, 16 px button, `outline: none`, no live region, 600 px banner, empty form not marked invalid, language not saved | **all 10 accessibility tests failed**, each for its own reason; the 4 offline tests passed |
| `broken-pwa/` | `sw.js` | also caches `/v1/api/locations/reports` | only **"report API calls are never stored in the cache"** failed; 13 passed |

Also checked against the Feature 44 IMP branch (#126): on 5–6 Dec, 16/16 file tests passed and its `sw.js` failed the 4 offline tests (it pre-cached a missing `/offline.html`). On 14 Dec (`9ccebb1`, contract updated so the offline fallback is a text answer from the service worker): **16/16 file tests and 4/4 offline tests passed**.

### Still to add

1. Screen-reader flow: a report can be completed using only accessible names (NFR-REP-045).
2. Sync states (`offline`, `queued`, `syncing`, `synced`, `failed`) are actually announced in the live region.
