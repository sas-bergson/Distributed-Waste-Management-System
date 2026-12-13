Feature 40: Map View and Filters — E2E Test Plan
Author: ANDOULO YADEO JOYCE LUCRECE
ICTU Matricule:** ICTU20233775
GitHub: @joyceandoulo61-max
Feature: 40 — Map View and Filters
Role: TEST
Claim: Map View and Filters — E2E Test Plan

 1. Objective

This document defines the end-to-end testing strategy for Feature 40: Map View and Filters.

The objective is to verify that dashboard users can access and interact with the waste-management map, understand the information displayed through markers and road styling, and use the available map filters.

The tests are designed to establish the expected behaviour before the complete dashboard map implementation is available.

Important: The test suite must not assume that unavailable backend services or frontend components are already implemented.

 2. What Is Being Tested

The E2E suite will cover the following areas:

| Area | Expected behaviour |
|---|---|
| Map access | The map view is accessible from the dashboard. |
| Map rendering | The map displays the available waste-location information. |
| Waste markers | Markers represent reported waste locations. |
| Marker palette | Marker colours follow the documented waste-volume categories. |
| Road styling | Road conditions use the documented visual styles. |
| Map legend | The legend is visible and explains the map symbols. |
| Accessibility | Map information is not communicated through colour alone. |
| Data freshness | Stale or unknown information is displayed using the documented grey style. |
| Filters | Available filters can be selected and their effects verified. |
| Map states | Loading, empty and error states are handled appropriately. |

3. Documented Visual Contracts

 3.1 Waste-volume marker palette

The project README defines the following marker colours:

| Waste-volume category | Range | Colour |
|---|---:|---|
| Empty / Clear | 0–10% | `#2E7D32` |
| Low | 11–40% | `#F9A825` |
| Moderate | 41–70% | `#EF6C00` |
| High | 71–90% | `#C62828` |
| Overflow | Above 90% or flagged | `#6A1B9A` |
| Unknown / Stale | No report for more than 7 days | `#9E9E9E` |

These values must be checked against the project's documented palette.

 3.2 Road-condition styling

| Road condition | Expected visual representation |
|---|---|
| Good / Paved | Solid 3px dark-green line (`#1B5E20`) |
| Degraded | Dashed 3px dark-amber line (`#F57F17`) |
| Unpaved / Dirt track | Dotted 3px brown line (`#6D4C41`) |
| Impassable / Blocked | Dark-red cross-hatch overlay (`#B71C1C`) |

 3.3 Legend and accessibility

The map legend must be visible on every map view.

The visual distinction between waste-volume categories must not rely exclusively on colour. The documented requirements also specify different marker sizes and shape glyphs.

Road conditions must remain distinguishable through line patterns, including in grayscale and for users with colour-vision deficiencies.

 4. E2E Test Scenarios

The following scenarios define the initial test coverage. Exact selectors and API contracts must be confirmed against the implemented dashboard.

| ID | Scenario | Expected result |
|---|---|---|
| MAP-001 | Open the map view | The map view is displayed without a fatal error. |
| MAP-002 | Load waste-location data | Available waste locations are represented on the map. |
| MAP-003 | Display waste markers | Each available location is represented by an appropriate marker. |
| MAP-004 | Verify the clear-volume category | Clear markers use the documented green colour. |
| MAP-005 | Verify the low-volume category | Low-volume markers use the documented amber colour. |
| MAP-006 | Verify the moderate-volume category | Moderate markers use the documented orange colour. |
| MAP-007 | Verify the high-volume category | High-volume markers use the documented red colour. |
| MAP-008 | Verify the overflow category | Overflow markers use the documented purple colour. |
| MAP-009 | Verify stale or unknown data | Stale or unknown markers use the documented grey style. |
| MAP-010 | Display the map legend | The legend is visible and explains the map symbols. |
| MAP-011 | Display good roads | Good roads use the documented solid-line style. |
| MAP-012 | Display degraded roads | Degraded roads use the documented dashed-line style. |
| MAP-013 | Display unpaved roads | Unpaved roads use the documented dotted-line style. |
| MAP-014 | Display blocked roads | Blocked roads use the documented cross-hatch style. |
| MAP-015 | Verify marker accessibility | Marker categories remain distinguishable through shape and size, not colour alone. |
| MAP-016 | Verify road accessibility | Road conditions remain distinguishable through their patterns. |
| MAP-017 | Use available map filters | Selecting a supported filter updates the displayed results according to its defined contract. |
| MAP-018 | Clear active filters | Clearing filters restores the unfiltered results. |
| MAP-019 | Load an empty map result | The interface handles an empty result without crashing. |
| MAP-020 | Handle a map-service failure | The interface handles an unsuccessful map-data request gracefully. |

Coverage note: Scenarios MAP-017 and MAP-018 are provisional. The exact filter types, combinations, defaults and expected API behaviour have not yet been established by an available Feature 40 specification.

#5. Mocked APIs vs Real Stack

 Mocked API tests

Mocked API responses should be used for deterministic visual and interaction tests.

The mocked dataset should include:

- Waste locations from the documented volume categories.
- At least one stale or unknown waste report.
- Road segments representing all documented road conditions.
- An empty response.
- A failed map-data request.

Mocking allows the suite to verify marker rendering, legend visibility, road styling and error handling without depending on unavailable backend services.

 Real-stack integration

Real-stack testing should be introduced when the required map services are available.

Feature 40 depends on Feature 24 (Viewport endpoint and cache). Integration tests should verify the connection between the dashboard and the actual viewport service once its API contract is available.

The suite must not invent endpoint URLs, query parameters, response fields or cache behaviour.

 6. Test Environment and Execution

**Framework:** Playwright  
**Runtime:** Node.js  
**Selector convention:** `data-testid`

Dashboard E2E suites are expected to maintain their own configuration until the shared test harness is available.

The exact Playwright configuration file, npm scripts, environment variables and execution commands must be confirmed from the actual project setup before being documented as executable commands.

Expected environment configuration:

| Variable / setting | Purpose |
|---|---|
| Dashboard base URL | Address of the dashboard under test. |
| Map API configuration | Connection to the map-data service or its mock. |
| Test environment | Identifies the E2E test environment. |

No actual environment variable names are assumed in this document.

 7. Expected Result Today

**Current status: `draft`**

The E2E scenarios define the expected behaviour but should not be reported as passing until the dashboard implementation and test execution are available.

At this stage:

- The official visual palette and road-style requirements are documented.
- The map legend and accessibility requirements are identified.
- The test scenarios are defined.
- The required Feature 24 viewport integration is not verified.
- The exact filter contract remains unconfirmed.
- The real-stack integration cannot yet be validated.

Test execution results must be added after the suite has been implemented and run.

8. Dependencies

| Dependency | Relationship | Status |
|---|---|---|
| Feature 24 — Viewport endpoint and cache | Required dependency for map data retrieval | Not verified in the inspected branch |
| Feature 25 — Palette and marker style | Defines marker visual conventions | Documented rules available in the project README |
| Feature 26 — Road style and legend | Defines road styling and legend conventions | Documented rules available in the project README |
| Feature 27 — Clustering | Related to map marker presentation | Implementation contract not verified |
| Feature 29 — Stale grey rendering | Defines stale-data presentation | Documented stale-data rule available in the project README |

 9. Known Gaps and Open Questions

The following items require clarification before the E2E suite can be considered complete:

1. What is the exact viewport endpoint and its request/response schema?
2. Which filters are officially supported by Feature 40?
3. Can multiple filters be combined?
4. What are the default filter values?
5. What is the expected behaviour when the viewport changes?
6. What is the expected marker interaction when a user selects a waste location?
7. What is the precise clustering behaviour at different zoom levels?
8. What is the exact stale-data timestamp rule and how is it represented in the API?
9. Which Playwright configuration and npm scripts should be used?
10. Which dashboard `data-testid` selectors are officially available?

These questions must be resolved against the implementation or an approved feature specification. They must not be treated as confirmed behaviour.

 10. Definition of Done

Feature 40 E2E testing can be considered complete when:

- The documented map scenarios are implemented.
- Marker colours match the approved palette.
- Road styles match the documented road-condition conventions.
- The map legend is visible and understandable.
- Accessibility requirements are verified.
- Supported filters behave according to their approved contract.
- Loading, empty and error states are tested.
- The viewport integration is verified when Feature 24 is available.
- Test execution results and known failures are documented.
- The suite can be executed using the confirmed project commands.

---

**Final status:** `draft` — test plan defined; implementation and execution evidence pending.