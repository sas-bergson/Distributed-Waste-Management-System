# Reference (IMP)

Technical reference pages written by the **IMP** of each dashboard feature, in the same pull
request as the code they describe.

| Expected file | Feature | Start from |
|---|---|---|
| `40-map-view.md` | 40: Map view and filters | `docs/templates/imp-technical-doc.md` |
| [`41-spf-queue.md`](41-spf-queue.md) | 41: SPF queue and live status | `docs/templates/imp-technical-doc.md` |
| `42-admin-ui.md` | 42: Admin and analytics UI | `docs/templates/imp-technical-doc.md` |

For a frontend feature, the template's sections mean:

- **API:** the endpoints and realtime topics the page calls (link the specs in `docs/api/`;
  do not copy them).
- **Data model:** the client-side state: what is cached, what a live event updates.
- **Configuration:** the `VITE_*` variables the feature reads.
- **Run and test locally:** how to start the dashboard and which tests cover the feature
  (link its page in [Testing](../testing/index.md)).

See [Where pages go](../index.md#where-pages-go) for naming rules.
