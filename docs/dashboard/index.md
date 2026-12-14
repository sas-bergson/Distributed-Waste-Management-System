# Operations dashboard

**Group 8:** Features 40, 41 and 42 · **Section set up by:** Egbe Michel Tambe (Feature 41, TEST) · **Last updated:** 2026-12-13

The operations dashboard (`frontend/dashboard`) is the operator's web interface. It shows the
colour-coded waste map (Objective 2), and it is where operators request the SPF and follow
each request live (Objective 3). It is a static React + MapLibre app served from the CDN
(container type **ED**); all data comes through the gateway.

!!! info "Status: in progress"
    No feature of this group is merged yet. Pages here describe the agreed contracts and the
    tests written against them; they become the reference as Features 40, 41 and 42 merge.

## Features in this group

| Feature | What the operator gets | Depends on | Objective |
|---|---|---|---|
| **40: Map view and filters** | Viewport-scoped map of waste locations with the palette, legend, clustering and filters (amount, road condition, freshness, request state). | Feature 24 (viewport endpoint) | 2 |
| **41: SPF queue and live status** | Queue of SPF requests next to the map: dispatch a request, follow `REQUESTED → ASSIGNED → IN_PROGRESS → COLLECTED` live, without refreshing. | Feature 36 (WebSocket hub) | 3 |
| **42: Admin and analytics UI** | Tenant administration and analytics views for supervisors and admins. | Feature 15 (tenant CRUD) | 3 |

## How it fits

```mermaid
flowchart LR
    OP["Operator<br/>(browser)"] --> DASH["frontend/dashboard<br/>Features 40 · 41 · 42"]
    DASH -->|HTTPS| GW["API gateway"]
    DASH <-->|WebSocket| GW
    GW --> MAP["map service<br/>viewport · palette (F24, F25)"]
    GW --> REQ["requests service<br/>SPF requests (F30)"]
    GW --> RT["realtime service<br/>live events (F36)"]
    GW --> TEN["tenancy<br/>tenants · roles (F15, F16)"]
```

- The dashboard never chooses its tenant: the gateway and every service take it from the
  access token ([tenant guard](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264)).
- Live updates use the ticket-based WebSocket protocol proposed in ADR-0003
  ([PR #287](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/287)).
- Map colours come from the versioned palette (Feature 25), never from hex values in components.

## Who writes what

Each role of a feature is covered by two students. The same student may take more than one
role or feature. Claims are tracked in GitHub Discussions; reply in your claim thread if this
table is out of date.

| Feature | IMP | TEST | DOC |
|---|---|---|---|
| 40 | Djoanddjo ([#252][c252]) | princessngoe90-code ([#216][c216]), joyceandoulo61-max ([#236][c236]) | 296Abosi ([#103][c103]), makanemajoie-ui ([#218][c218]) |
| 41 | Egbemichel ([#300][c300]) | Egbemichel ([#254][c254]) | 296Abosi ([#123][c123]), forekeaun-rgb ([#221][c221]) |
| 42 | Yemel-art ([#175][c175]), Darylgabin ([#177][c177]) | Egbemichel ([#301][c301]) | 296Abosi ([#127][c127]), owonaguy-byte ([#253][c253]) |

[c103]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/103
[c123]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/123
[c127]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/127
[c175]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/175
[c177]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/177
[c216]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/216
[c218]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/218
[c221]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/221
[c236]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/236
[c252]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/252
[c253]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/253
[c254]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/254
[c300]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/300
[c301]: https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/301

## Where pages go

Every page of this group lives under `docs/dashboard/`, so the site shows the group as one
section. Prefix file names with the feature number: the menu is sorted by file name, so the
pages of each feature stay together and in order.

| Role | Folder | File name | Content |
|---|---|---|---|
| **IMP** | [`reference/`](reference/index.md) | `<feature>-<slug>.md`, e.g. `41-spf-queue.md` | Technical reference, from `docs/templates/imp-technical-doc.md` |
| **DOC** | [`guides/`](guides/index.md) | `<feature>-<slug>.md`, e.g. `41-spf-queue-guide.md` | Step-by-step guide for operators; ADRs go in `docs/architecture/adr/` |
| **TEST** | [`testing/`](testing/index.md) | `<feature>-<slug>.md`, e.g. `41-spf-queue-e2e.md` | What is tested, how to run it, what passes and what fails |

When two students share a role, agree on who owns which file, or split one page into clearly
named sections, so you never edit the same lines.

## Before opening your pull request

1. Write only in your own file under `docs/dashboard/`; do not edit `mkdocs.yml`.
2. Use relative links to other pages (`../reference/41-spf-queue.md`). A link to a missing
   page fails the build.
3. Run the same check as CI:

    ```bash
    python -m pip install -r docs/requirements.txt
    mkdocs build --strict
    mkdocs serve   # preview at http://127.0.0.1:8000
    ```

4. Put your full name, matricule, GitHub username and feature/role in the PR description and
   in a PR comment.

## Related

- [Documentation contribution policy](../CONTRIBUTING-docs.md)
- [`SUB_MODULES.md`, Group 8](https://github.com/sas-bergson/Distributed-Waste-Management-System/blob/main/SUB_MODULES.md#group-8--dashboard-frontend-3-features-9-modules)
