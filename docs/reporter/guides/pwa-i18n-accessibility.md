# Reporter PWA, internationalization and accessibility

**Feature:** 44 (DOC) · **Objective:** 1 · **Status:** draft

This guide describes what the Reporter app must do to be installable, usable offline,
available in English and French, and accessible. It is for people who build, test or
review the app.

## How to read this page

!!! warning "The app cannot be run yet"
    This page separates what is required from what has been written.

The labels used below are:

| Label | Meaning |
|---|---|
| **Required** | The contract or a test asks for it. It is not proof that it works. |
| **In PR #126** | A file in the implementation pull request contains it. It was read, not run in a browser. |
| **Missing** | Required, but not found in PR #126. |

Sources, at the versions this page was written from:

- Implementation (IMP), [PR #126](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/126), commit `6fa5054`
- Contract, [`reporter-pwa.yaml`](https://github.com/sas-bergson/Distributed-Waste-Management-System/blob/6fa5054/docs/api/reporter-pwa.yaml), written in French
- Tests (TEST), [PR #102](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/102), commit `8b9247f`

Both pull requests were unmerged when this page was written, so their content can change.

## Scope

Feature 44 adds the PWA, translation and accessibility layer to the report form of
Feature 43. It is delivered as static files with no backend of its own. Reports are sent
through the gateway to `POST /v1/api/locations/reports` (Feature 18).

Photo upload (Feature 19), server-side idempotency (Feature 20) and login (Feature 12)
are outside this feature.

## How the parts fit together

```mermaid
flowchart LR
    U([Citizen or field agent]) --> P[Reporter PWA]
    P <--> SW[Service worker]
    SW <--> C[(Browser cache)]
    P -. planned .-> Q[(Offline queue<br/>IndexedDB)]
    P --> G[API gateway]
    G --> R[Waste report API<br/>Feature 18]
```

## Files

In PR #126, under `frontend/reporter/public/`:

| File | Purpose |
|---|---|
| `manifest.webmanifest` | Lets the browser install the app |
| `sw.js` | Service worker: caching and offline behaviour |
| `locales/en.json` | English labels |
| `locales/fr.json` | French labels |

**Missing:** `offline.html`, the form itself, and the code that registers the service worker.

## Installation

**In PR #126:** the manifest names the app "DWMS Reporter" (short name "Reporter"),
starts at `/`, opens in `standalone` mode and uses the theme colour `#2E7D32`. It
declares SVG icons of 192x192 and 512x512, plus a 512x512 `maskable` icon.

Installing the app in a browser has not been verified.

## Offline behaviour

**In PR #126**, `sw.js` handles each request like this:

```mermaid
flowchart TD
    A[Request] --> B{GET, and not<br/>report or API traffic?}
    B -- No --> Z[Not intercepted]
    B -- Yes --> N{Network reachable?}
    N -- Yes --> S[Return response<br/>and cache a copy]
    N -- No --> H{In cache?}
    H -- Yes --> K[Return cached copy]
    H -- No, page navigation --> O[Show offline message]
```

| Situation | Behaviour |
|---|---|
| Installation | Stores `/`, the manifest and both locale files in the cache `dwms-reporter-v1` |
| `GET` request | Tries the network first and stores the response; uses the cache if the network fails |
| Page not cached, no network | Returns the text "You are offline. / Vous êtes hors ligne." |
| Non-`GET` request, or a path containing `/reports` or starting with `/v1/api/` | Not intercepted, so never cached |
| Activation | Deletes caches with a different name |

!!! danger "Known gaps"
    - **Missing:** the contract and tests require `/offline.html`. The service worker
      returns plain text instead.
    - The worker stores responses without checking their status, so an error page can be
      cached.
    - Installation fails if any listed file, including `/`, cannot be fetched.

### Queued reports

```mermaid
sequenceDiagram
    participant A as Reporter app
    participant Q as Offline queue
    participant G as API gateway
    Note over A,G: Planned behaviour, not yet implemented
    A->>Q: Save report while offline
    Note over A,Q: Connection returns
    Q->>A: Oldest report first
    A->>G: POST with X-Idempotency-Key
    G-->>A: Confirmed
    A->>Q: Mark as synced
```

**Required** by the contract: a report made without a network is kept in IndexedDB and
replayed first in, first out when the connection returns. `observed_at` keeps the time
the waste was seen. The report identifier is sent as `X-Idempotency-Key`.

**Missing:** PR #126 contains no queue or replay code.

## Languages

**Required:** English (`en`, default) and French (`fr`). The choice is kept on the device,
sent as `Accept-Language`, and reflected in `<html lang>`. Field names, enum values and
error codes are never translated. Errors are chosen by `error.code`, not by the server's
message text.

**In PR #126:** `en.json` and `fr.json`, with sections `meta`, `form`, `amount_bucket`,
`waste_type`, `location_source`, `errors` and `sync`.

**Missing:** the language selector, saving the choice, and loading the labels into the page.

To add or change a label, edit both locale files and keep the same keys in each.

## Accessibility

The target is WCAG 2.2 level AA. Everything in this table is **Required**. None of it can
be checked until the form exists.

| Check | Requirement |
|---|---|
| Contrast | At least 4.5:1 for text; 3:1 for large text and interface components |
| Colour | Never the only signal; amount levels also show a text label and glyph. Light amber `#F9A825` is about 2:1 on white |
| Labels | Every field, including the language selector, has a visible linked label |
| Target size | Buttons, links and fields at least 24x24 CSS px |
| Keyboard | The whole form works with the keyboard, with visible focus |
| Errors | `aria-invalid` and `aria-describedby` on invalid fields |
| Status | `offline`, `queued`, `syncing`, `synced` and `failed` announced through a live region |
| Reflow | No horizontal scrolling at 320 px width |
| Language | `<html lang>` follows the selection, and the selection survives a reload |

The TEST suite's README traces these tests to requirements FR-REP-091 and NFR-REP-040,
043, 045, 046, 050 and 051. Those requirement texts were not checked for this page.

## Testing

The tests are in `tests/e2e/reporter/fr-a11y/` on the PR #102 branch.

```bash
cd tests/e2e/reporter/fr-a11y
pnpm install
pnpm test
```

Without `REPORTER_URL`, only the manifest and locale file checks run. Browser checks need
a running app:

```bash
pnpm exec playwright install chromium
REPORTER_URL=http://localhost:5173 pnpm test
```

In PowerShell, set the variable first: `$env:REPORTER_URL="http://localhost:5173"`.

### Results reported by the TEST author

These come from the
[TEST README](https://github.com/sas-bergson/Distributed-Waste-Management-System/blob/8b9247f/tests/e2e/reporter/fr-a11y/README.md).
They were not rerun for this page.

- Against PR #126 as it was on 5 and 6 December: 16 of 16 file tests passed, and the 4
  offline tests failed because `/offline.html` was listed for caching but did not exist.
- PR #126 changed `sw.js` after that date, so these results may no longer apply.

The suite does not yet cover a full screen-reader flow or announcement of each sync state.

## Deployment

**Required** by the contract: serve the files from a CDN, with `Cache-Control: no-cache`
for the manifest and locale files, and `no-cache, no-store, must-revalidate` for `sw.js`.
No CDN configuration is part of PR #126.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Service worker never becomes active | A file in `ASSETS_TO_CACHE` cannot be fetched, or the app does not register `sw.js` |
| Old content after an update | The network failed and the cached copy was served |
| Browser tests are all skipped | `REPORTER_URL` is not set |

## Related

- [ADR: Reporter PWA icons and caching](../../architecture/adr/reporter-pwa-icons-and-caching.md)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
