# frontend/dashboard

Operator dashboard of DWMS (Group 8). Static React + TypeScript + Vite app, with MapLibre,
TanStack Query and Tailwind. It talks only to the gateway.

It contains, in French and English:

- Feature 40: the map view, filters and the list of locations (`/`). Reference page:
  `docs/dashboard/reference/40-map-view.md`.
- Feature 42: the admin pages, members and roles (`/admin/members`), districts
  (`/admin/tenants`) and waste-volume analytics (`/admin/analytics`). Reference page:
  `docs/dashboard/reference/42-admin-ui.md`. In mock mode, add `?role=operator` (or `admin`,
  `citizen`, ...) to the address to try another role.

```bash
pnpm install
pnpm dev:mock   # fixture data, no backend needed: http://localhost:3000
pnpm test
```
