# Testing documentation

This section documents how DWMS features are tested, starting with
**Feature 43, Report form + offline** (tester branch `test/obj1/fr-offline-e2e`).

| Page | Read it to learn |
|---|---|
| [Feature 43 test plan](fr-offline-e2e-test-plan.md) | Every test case (A1 to B14), how to run the suite, manual checks |
| [Design decisions](fr-offline-e2e-design.md) | Why the tests are built this way, with the alternatives we rejected |
| [Diagrams](fr-offline-e2e-diagrams.md) | Use cases, sync sequence and queue states, each mapped to the tests that cover it |
| [Results, bandwidth and coverage](fr-offline-e2e-results-and-coverage.md) | The result report format, network profiles for the tests, and coverage targets |
| [Recommendations](fr-offline-e2e-recommendations.md) | What the implementer and the documenter should do, and why |

!!! note "Current status"
    The reporter app (Feature 43 implementation) is not merged yet, so the e2e suite has
    **not been run** against a real app. Numbers in these pages are test counts taken from
    the spec files, never measured results.
