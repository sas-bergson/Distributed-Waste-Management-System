# Results, bandwidth and coverage

## 1. How test results are reported

Every run, local or CI, is summarised in the same format so two runs can be compared.

### What the suite produces

Playwright is configured today with the `list` and `html` reporters. A third one, `json`, is proposed:

| Reporter | File | Used for |
|---|---|---|
| `list` | terminal | Reading a run live |
| `html` | `playwright-report/` | Opening a failed test with its trace and screenshots |
| `json` (proposed) | `test-results/results.json` | Building the summary table below (see recommendation T3) |

`playwright-report/` and `test-results/` are already ignored by git, so evidence is
attached to the PR or CI run, never committed.

### Summary table (paste this in the PR under "Result")

| Field | Value |
|---|---|
| Date and commit | `<date>`, `<short hash>` |
| App under test | `<branch or PR of feat/obj1/fr-form>` |
| Browser and OS | `<chromium version>`, `<OS>` |
| Network profile | `<profile from section 2>` |
| Passed / failed / skipped / fixme | `<n>` / `<n>` / `<n>` / `<n>` |
| Duration | `<mm:ss>` |
| Evidence | `<link to HTML report or CI artifact>` |

### Per-case table (only failed cases, plus any case that behaved unexpectedly)

| ID | Test | Status | Expected | Actual | Evidence |
|---|---|---|---|---|---|
| `<B9>` | `<name>` | `<failed>` | `<state = failed, no retry>` | `<observed>` | `<trace link>` |

### Status vocabulary

| Status | Meaning | Action |
|---|---|---|
| passed | Behaviour matches the contract | None |
| failed | Behaviour differs | Open an issue for the implementer with the ID, expected, actual and trace |
| fixme | Blocked by another feature | Names the blocking feature; re-enable when it merges |
| skipped | Not run on this environment | State why |

### Current result

| Field | Value |
|---|---|
| Suite size | 39 tests: 23 form, 16 offline |
| Runnable now | 37 (2 are `fixme`: photo sync, server-side replay) |
| Executed | **0**: the reporter app is not merged, so no run exists |

## 2. Bandwidth profiles

*"Bandwidth for the test"* here means the **network conditions the tests run under**.
Reporters are field agents, and the Feature 20 contract itself gives the example of a
field agent on 3G retrying a request. Testing only on a fast connection would miss
timeouts, double taps and half-finished requests.

| Profile | Down | Up | Latency | Purpose |
|---|---|---|---|---|
| `online` | no limit | no limit | none | Default for all form tests |
| `fast-3g` | 1.6 Mbit/s | 750 kbit/s | 150 ms | Sync with a slow but steady link |
| `slow-3g` | 400 kbit/s | 400 kbit/s | 400 ms | Double-submit, retry and timeout behaviour |
| `offline` | none | none | none | Queue tests (`context.setOffline(true)`) |
| `flaky` | switches online / offline every 500 ms | | | Connection drop mid-sync (B11), flapping (B13) |

These values are **our choice**, in the range of common browser throttling presets, not a
project requirement. Agree them with the team and change them in one place.

Chromium can apply a profile through the DevTools protocol. Proposed helper (not yet in
the suite):

```ts
// tests/e2e/reporter/network.ts (proposed)
import type { BrowserContext, Page } from '@playwright/test';

export const PROFILES = {
  'fast-3g': { latency: 150, downloadThroughput: 200_000, uploadThroughput: 93_750 }, // bytes per second
  'slow-3g': { latency: 400, downloadThroughput: 50_000, uploadThroughput: 50_000 },
} as const;

export async function throttle(context: BrowserContext, page: Page, name: keyof typeof PROFILES) {
  const cdp = await context.newCDPSession(page); // Chromium only
  await cdp.send('Network.emulateNetworkConditions', { offline: false, ...PROFILES[name] });
}
```

**What we expect to learn from throttled runs**

| Question | Test | Why it matters |
|---|---|---|
| Is a slow request sent twice if the user taps again? | A12 on `slow-3g` | The most likely cause of real duplicates |
| Does the app time out too early and report a failure that actually succeeded? | B5 on `slow-3g` | A false "failed" leads to a resend |
| Does the queue stay in order when requests overlap? | B6 on `fast-3g` | FIFO must survive latency |

Throttling is Chromium-only, so these runs are tagged and run in one browser.

## 3. Test coverage

Two different things are called "coverage". We keep them separate.

### 3.1 Requirement coverage (what the e2e suite owns)

Measured by the traceability table in the [diagrams page](fr-offline-e2e-diagrams.md#4-traceability-requirement-to-tests).
Today 7 of 8 listed requirements have at least one test. The uncovered one is "report
appears on the map after sync", which needs the real stack.

### 3.2 Code coverage (what the unit tests own)

E2E tests do not give meaningful line coverage of the app, so code coverage targets apply
to the implementer's **unit tests** (Vitest, `--coverage`).

`CONTRIBUTING.md` lists "Testing Requirements" in its contents but the section is missing
from the file, so there is **no official threshold**. The targets below are proposals to
agree with the implementer and the reviewers.

| Area | Lines | Branches | Why this level |
|---|---|---|---|
| Queue and sync logic (ordering, retry, error classes) | 90 % | 85 % | Bugs here lose or duplicate field reports |
| Validation (coordinates, enums, description length) | 100 % of rules, one test per rule | n/a | Each rule is a line in the API contract |
| API client (request building, header, error mapping) | 85 % | 80 % | A wrong path or header is silent until integration |
| UI components | 70 % | n/a | Wiring is covered by e2e; unit tests check rendering states |

A percentage alone proves little. Reviewers should also check that tests **assert
behaviour** (a 422 is not retried) and not only that lines execute.

### 3.3 Unit tests the tester asks the implementer to include

| Unit under test | Cases |
|---|---|
| Coordinate validation | -90, 90, -180, 180 accepted; 90.0001, NaN, empty rejected |
| Description | 500 characters accepted, 501 rejected |
| Payload builder | Only the 8 allowed keys; `location_source` is `gps` or `manual_pin` |
| Queue | Items come out in capture order; item survives a simulated reload |
| Retry policy | 5xx and network error retry; 422 stops; 401 keeps the item |
| Idempotency | Same `local_id` on every retry of one report; different reports get different ids |
| API client | Sends `Idempotency-Key`, path `/v1/api/locations/reports`, maps fetch failure to "network unreachable" |

The implementer's early PR already has `mockReportApi.test.ts`; these cases extend that
approach to the real queue and client.
