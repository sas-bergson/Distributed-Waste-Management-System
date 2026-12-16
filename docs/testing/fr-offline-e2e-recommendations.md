# Recommendations for the implementer and the documenter

Each recommendation says what to do, why, and which test or document it relates to.

## For the implementer (Feature 43, `feat/obj1/fr-form`)

| # | Recommendation | Why | Related |
|---|---|---|---|
| I1 | Follow the contract names exactly: lowercase enums, 8 waste types, `latitude`, `longitude`, `description`, `observed_at`, `accuracy_m`, `location_source` (`gps` / `manual_pin`) | The API rejects anything else with 422, and the earlier mock used different names | A2, A3, A9, A8e |
| I2 | Add a real HTTP client behind a switch (for example `VITE_API_MODE=http`) next to the in-memory mock | Tests can only check the path, header and body if a request is actually sent | All A and B tests |
| I3 | Send `Idempotency-Key` equal to the queue item's `local_id` (ULID), reused on every retry | This is what Feature 20 reads. A new key per retry defeats duplicate protection | B12, B13 |
| I4 | Store the queue in IndexedDB as `{ local_id, payload, queued_at, state, attempts }` | The Feature 44 contract defines this shape, and tests read it directly | B2, B3, B4 |
| I5 | Do not retry a 422. Mark the item `failed` and show why | An endless retry loop drains battery and data on a field agent's phone | B9 |
| I6 | Keep the item on 401 and ask the user to sign in again | The report may be the only record of what the agent saw | B10 |
| I7 | Expose the agreed `data-testid` names (see `contract.ts`) | Tests find elements by name, not by text, so translations and wording changes do not break them | All |
| I8 | Take `observed_at` when the user submits, not when the sync runs | Staleness on the map is computed from it | B7 |
| I9 | Write unit tests for the cases in section 3.3 of the [results page](fr-offline-e2e-results-and-coverage.md) and report coverage in the PR | Fast checks of the logic before the slower browser tests | Coverage targets |
| I10 | Disable the submit button while a request is in flight | Prevents a double tap on a slow link creating two reports | A12 |
| I11 | Escape user text (render as text, never as HTML) | `description` is shown back to other users | A13 |

## For the documenter (`docs/obj1/fr-guide` and related)

| # | Recommendation | Why |
|---|---|---|
| D1 | Document the offline behaviour as a short procedure: Purpose, Before you start, Steps, Verify, Troubleshoot | This is the pattern in `docs/CONTRIBUTING-docs.md`, and the field agent needs to know what "queued" means |
| D2 | Explain the four queue states in user words (waiting, sending, sent, could not send) and what the user should do for each | The tests assert the stored states; the user sees only words |
| D3 | List the 8 waste types and 5 amount buckets once, in a table, copied from the API spec | Avoids the drift we found between the README, the API and the app |
| D4 | State clearly what happens on a validation error (not retried, must be edited) and on an expired login (kept, sign in again) | Matches B9 and B10, and prevents support questions |
| D5 | Reference `docs/api/` files with a relative link or the Swagger UI tag, never copy field lists by hand | A copied list becomes wrong the next time the API changes |
| D6 | Use a Mermaid diagram for the offline flow. The [sequence diagram](fr-offline-e2e-diagrams.md#2-offline-submit-and-sync-sequence) can be reused | One diagram replaces a page of description |
| D7 | Run `mkdocs build --strict` before every docs PR | The docs check fails on any warning, and the docs CI rejects the PR |
| D8 | Give each new page a lowercase kebab-case name and put it in `docs/<area>/`, with an `index.md` for a new area | Navigation is generated from the folder tree, so there is no menu to edit |

## For the tester (this PR)

| # | Next step | Blocked by |
|---|---|---|
| T1 | Run the suite against `feat/obj1/fr-form` and paste the summary table in the PR | Feature 43 merge |
| T2 | Re-enable the photo test | Feature 19 |
| T3 | Add the `json` reporter and a small script that turns `results.json` into the summary table | Nothing |
| T4 | Add the network helper and tag the throttled tests | Agreement on the profiles |
| T5 | Add a real-stack test that checks the row in `locations.waste_reports` | Feature 18 plus Docker Compose |
| T6 | Move onto the shared e2e harness | Feature 50 |
