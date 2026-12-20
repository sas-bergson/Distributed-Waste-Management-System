# Reporter PWA, i18n and Accessibility (Feature 44)

Documentation for the `reporter` frontend module under **Objective 1** of the Distributed
Waste Management System (DWMS). This feature makes the reporter client installable as a
Progressive Web App (PWA), supports English (`en`) and French (`fr`) localisation, and
enforces WCAG 2.2 Level AA accessibility.

## Scope & Responsibilities
- **Role & Feature:** Feature 44 (`IMP` — implementation) on branch `feat/obj1/hol_odile/fr-pwa`.
- **Target client:** Static edge bundle served from `frontend/reporter/` and integrated with
  the DWMS gateway (`POST /v1/api/locations/reports`, with offline queueing in IndexedDB).

## Reference & Specifications
- **PWA, i18n & Accessibility guide:** See [PWA, i18n and Accessibility Reference](reference/pwa-i18n-a11y.md).
- **OpenAPI contract:** Defined in [`docs/api/reporter-pwa.yaml`](../api/reporter-pwa.yaml)
  and embedded in the reference page via `<swagger-ui src="../../api/reporter-pwa.yaml"/>`.

## Documentation Guidelines
Keep edits scoped to the `reporter` documentation files and `docs/api/reporter-pwa.yaml`.
See [Contributing to the docs](../CONTRIBUTING-docs.md).
