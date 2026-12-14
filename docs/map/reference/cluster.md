# Clustering (Feature 27)

**Service:** `map` · **Owner (IMP):** @josephpeffyy59-hub · **DOC:** Asiru Abdullahi Yakubu (ICTU20261113, @eddin2005) · **Status:** draft — planned; no branch found on the owner's fork at assembly time (checked 13 Dec 2026) · **Owner review:** pending — the owner has not confirmed this page

## Purpose

At low zoom a dense district can hold thousands of markers. Feature 27 groups nearby markers into one cluster bubble, so the map stays readable and responsive. As the operator zooms in, clusters split into their members without a full re-fetch.

## Where it fits

```mermaid
flowchart LR
  Client --> Viewport[viewport endpoint<br/>Feature 24]
  Viewport --> Cluster[clustering<br/>Feature 27]
  Cluster -->|"cluster features<br/>at low zoom"| Client
  Cluster -->|"plain features<br/>at high zoom"| Client
```

Feature 27 depends on Feature 24 (`SUB_MODULES.md`, Week 5). It is not a new service: it changes what the viewport endpoint returns at low zoom.

## API

**Planned — confirm with the owner.** Expected shape: the viewport response gains cluster features at low zoom. Each cluster carries a count and the highest amount bucket in the cluster, so the bubble colour never understates severity.

| Question | To confirm |
|---|---|
| Cluster radius / grid size | Owner to state, with zoom thresholds |
| Zoom levels where clustering applies | Owner to state |
| Cluster fields in GeoJSON properties | e.g. `cluster: true`, `cluster_id`, `point_count`, `max_bucket` |
| Split behaviour on zoom | Client-side from cached data, or new request? |

No OpenAPI file exists yet, so this page has no `swagger-ui` block.

## Data model

No new tables. Clustering is computed at read time from Feature 21 locations, or client-side by the map library (for example MapLibre's built-in clustering) from the viewport GeoJSON. The owner must pick one and record the choice here — an ADR (`docs/obj2/cluster-adr`) is the DOC deliverable for this feature.

## Configuration

Planned — confirm names and defaults with the owner.

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `CLUSTER_MAX_ZOOM` | no | to confirm | Above this zoom, return plain features |
| `CLUSTER_RADIUS_PX` / grid size | no | to confirm | Grouping distance |

## Errors

Planned table — fill from the implementation. Expected cases: invalid `zoom` or `bbox` (400, same as Feature 24); a cluster id that no longer exists when a client opens a cluster (404 or an empty, well-formed response — owner to confirm).

## Run and test locally

Planned. The TEST deliverable is `test/obj2/cluster-zoom`: screenshots at low zoom (clustered) and high zoom (unclustered), per `.github/PULL_REQUEST_TEMPLATE.md`. Record the exact commands here when the code lands:

```bash
# planned — e.g. python -m pytest services/map/tests -q
```

## Limits and known gaps

- Blocked by Feature 24 (viewport endpoint). Do not start before its response shape is fixed.
- A cluster bubble must show the worst bucket inside it and must keep the legend (Feature 26) true. Colour alone must never carry the count — show the number.
- Greyscale and colour-vision checks are required before merge (PR template).

## Related

- [Viewport endpoint and cache](viewport.md) (Feature 24)
- Palette page: `docs/map/reference/palette.md`, "Palette loader and style tokens" (Feature 25), for bucket order and `size_rank`. The page arrives with PR #243, so it is not a link here yet.
- Catalogue entry: `SUB_MODULES.md`, Group 5, Feature 27 (`feat/obj2/cluster`, PS map, depends on 24)
- DOC deliverable: `docs/obj2/cluster-adr`
