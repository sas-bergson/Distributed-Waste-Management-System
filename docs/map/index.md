# Map service

The `services/map` module holds the map style assets: the colour palette, its loader, the legend payload and the contrast gate.

Draft reference pages for the MAP features. Feature 25 (palette) is in PR #243; this set covers the remaining features.

- [Viewport endpoint and cache](reference/viewport.md) — Feature 24: draft, planned. Includes the Feature 21 viewport-e2e emphasis (`test/obj2/viewport-e2e`).
- [Road style and legend](reference/road-legend.md) — Feature 26: draft.
- [Clustering](reference/cluster.md) — Feature 27: draft, planned.
- [MVT tile endpoint](reference/mvt-tiles.md) — Feature 28: draft, planned.
- [Stale grey rendering](reference/stale-render.md) — Feature 29: draft.
- [How the MAP features are tested](testing.md) — the command for each suite, the last real result, and what is not run.

## Objective 1 pages that the map depends on

The map reads data that Objective 1 produces. Feature 21 is the Objective 1 page
the map depends on:

- PostGIS schema and seeding — Feature 21, the `locations` schema. The page is
  `docs/locations/reference/postgis.md`, in PR #324, so it is named here, not
  linked.
