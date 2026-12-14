# frontend/dashboard

Operator dashboard of DWMS (Group 8). Static React + TypeScript + Vite app, with MapLibre,
TanStack Query and Tailwind. It talks only to the gateway.

This first part contains Feature 40: the map view, filters and the list of locations, in French and English. Its reference page is
`docs/dashboard/reference/40-map-view.md`.

```bash
pnpm install
pnpm dev:mock   # fixture data, no backend needed: http://localhost:3000
pnpm test
```
