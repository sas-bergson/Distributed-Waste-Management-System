# Guides (DOC)

Task-oriented guides for **operators** using the dashboard, written by the **DOC** role of each
feature.

| Expected file | Feature | Typical tasks |
|---|---|---|
| `40-map-view-guide.md` | 40: Map view and filters | Read the legend, filter by amount and road condition, zoom into clusters |
| `41-spf-queue-guide.md` | 41: SPF queue and live status | Request the SPF for a location, follow a request live, filter the queue |
| `42-admin-ui-guide.md` | 42: Admin and analytics UI | Manage a tenant's members and roles, read the analytics views |

A guide must agree with the feature's [reference page](../reference/index.md) and its
contracts. Where it fits, follow the pattern from the
[documentation policy](../../CONTRIBUTING-docs.md#write-examples-readers-can-trust):
purpose, before you start, steps, verify, troubleshoot. Screenshots go in
`docs/dashboard/assets/` with meaningful alternative text.

Design decisions (for example, how the queue is sorted) belong in an ADR under
`docs/architecture/adr/`, linked from the guide.
