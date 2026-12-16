# Feature 43 test design decisions

Each decision below states what we chose, why, and what we rejected. The aim is that a
reviewer can disagree with a specific reason instead of with a vague preference.

## 1. What is under test, and what is not

| In scope | Out of scope (and who owns it) |
|---|---|
| Report form: fields, validation, GPS and manual location | Photo upload (Feature 19) |
| Offline queue stored on the device (IndexedDB) | Server-side duplicate rejection (Feature 20) |
| Deferred sync: order, retry, failure handling, no client-side duplicates | Cold start with no network, installability, language, accessibility audit (Feature 44, `fr-a11y/`) |
| The request the app sends (path, fields, header) | The report appearing on the map (Objective 2, needs the real stack) |

**Why:** a test that crosses into another feature fails for reasons its owner must fix.
Keeping the boundary explicit stops the PR from being blocked by work that is not ours.

## 2. Test levels

```mermaid
flowchart TB
    E2E["E2E, real stack<br/>docker compose + PostGIS<br/>(planned, after Feature 18 and 43 merge)"]
    MOCK["E2E, mocked API<br/>Playwright + page.route<br/>(this PR: 37 runnable tests)"]
    UNIT["Unit tests<br/>Vitest in frontend/reporter<br/>(implementer)"]
    UNIT --> MOCK --> E2E
```

| Level | Owner | Catches | Cost |
|---|---|---|---|
| Unit (Vitest) | Implementer | Wrong logic in validation, queue ordering, retry rules | Seconds, no browser |
| E2E, mocked API (Playwright) | Tester | Wiring bugs: form to queue to IndexedDB to network, browser offline events | Tens of seconds, needs a browser |
| E2E, real stack | Tester, later | Contract drift between app and API, database storage | Minutes, needs Docker |

**Why this split:** most offline bugs are timing and storage bugs that only appear in a
real browser (reload while offline, two tabs, a connection that drops mid-request). Unit
tests cannot reproduce them. Conversely, running the full stack for every case would be
slow and would make failures hard to locate. The mocked level gives fast, deterministic
control of server answers (503, 422, 401) that a real server would not produce on demand.

## 3. Tool: Playwright

- **Chosen:** Playwright, because `context.setOffline()` simulates network loss for a whole
  browser context (including a second tab), it can intercept requests (`page.route`),
  grant or deny geolocation, and it is the end-to-end tool named in `CONTRIBUTING.md`.
- **Rejected:** Cypress (it does not drive several tabs in one test, which we need for the
  duplicate-sync case); manual testing only (not repeatable, cannot run in CI).

## 4. One shared contract file

`tests/e2e/reporter/contract.ts` holds the endpoint, enums, header name, payload keys,
selectors and IndexedDB names. **Why:** the first review showed three of our assumptions
were wrong (waste types, path, header). With one file, each correction was a one-line
change instead of an edit across 39 tests.

Sources of truth, in order: `docs/api/locations.yaml` (Feature 18), the Feature 20
implementation, `docs/api/reporter-pwa.yaml` (Feature 44). When they disagree we follow the
server, because only the server decides whether a request works.

## 5. Mock the API, do not use the app's in-memory mock

The implementer's early PR uses an in-memory `MockReportApi` that never sends an HTTP
request. Our tests intercept real HTTP calls, so they need a real HTTP client behind a
switch. **Why we insist:** if the app never sends a request in tests, nothing proves that the
path, header and field names match the API, and that mismatch is exactly the bug class
the reviews found.

## 6. Failures are expected until the feature exists

The first artefact of the TEST role is a failing test. A suite that passes against nothing
would prove nothing. Tests become meaningful when they fail first and pass after the
implementation lands.

## 7. Flakiness rules

- No fixed `waitForTimeout` to wait for success. Use `expect.poll` or web-first assertions.
  The only fixed waits are *negative* checks ("no second request was sent"), where
  waiting is the only way to observe the absence of an event.
- Every test starts from a fresh browser context, so queued data never leaks between tests.
- The mocked server answers by request count (for example 503, 503, then 201), not by time.
