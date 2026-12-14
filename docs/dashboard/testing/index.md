# Testing (TEST)

How each dashboard feature is tested, written by the **TEST** role. A reader should be able to
run the tests and understand a failure without reading the test code.

| Expected file | Feature | Suite location |
|---|---|---|
| `40-map-view-e2e.md` | 40: Map view and filters | `tests/e2e/dashboard/fe-map/` |
| [`41-spf-queue-e2e.md`](41-spf-queue-e2e.md) | 41: SPF queue and live status | `tests/e2e/dashboard/fe-spf/` |
| [`42-admin-ui-e2e.md`](42-admin-ui-e2e.md) | 42: Admin and analytics UI | `tests/e2e/dashboard/fe-admin/` |

Each page covers:

1. **What is tested:** behaviours and contract rules, as a table.
2. **What it runs against:** mocked APIs or a real stack, and why.
3. **How to run it:** exact commands and required environment variables.
4. **Expected result today:** what passes, what fails and why (failing-first is fine when
   stated).
5. **Known gaps:** contract questions still open, with links.

!!! tip "Shared test conventions"
    Dashboard suites use Playwright with `data-testid` selectors. Until Feature 50 provides a
    shared harness, each suite keeps its own configuration in its folder.
