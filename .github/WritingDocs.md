## How to write docs for DWMS: a typical workflow (for IMP, DOC and TEST roles, and any team)

> **Status.** This describes how it works once PR #248 (the skeleton) is merged and the webhook from this discussion is added. Until then the same steps work on your machine (preview) and in CI, but the public site is not updated automatically.
>
> **Updated:** added the IMP technical page and the split of each service folder by role. As said in class, an IMP provides the technical documentation of their implementation. 

### 1. The idea in one picture

```mermaid
flowchart LR
  A[You write Markdown in your folder under docs/] --> B[Open a PR]
  B --> C{CI: mkdocs build --strict}
  C -- fails --> A
  C -- passes --> D[Review and merge]
  D --> E[Read the Docs rebuilds]
  E --> F[Site updated]
```

### 2. Where things go

```text
docs/
├── index.md                 shared home page (do not edit)
├── CONTRIBUTING-docs.md     the rules below
├── templates/               templates (not published); start here
│   └── imp-technical-doc.md
├── api/                     OpenAPI files (keep a file and the files it references together)
├── architecture/adr/        decision records (ADRs)
├── runbooks/                operations runbooks
└── analytics/               <- ONE FOLDER PER SERVICE/GROUP (example)
    ├── index.md             landing page (required)
    ├── reference/           IMP: technical pages, one file per feature
    │   ├── volume.md        (Feature 45 IMP)
    │   └── export.md        (Feature 47 IMP)
    └── guides/              DOC: tutorials and how-tos, one file per feature
        └── 02-export-guide.md   (Feature 47 DOC)
```

| Role | Writes in | What |
|---|---|---|
| **IMP** | `docs/<service>/reference/<feature>.md` | Technical page of the implementation (see the template). Written **with the code, in the same PR as the code.** |
| **DOC** | `docs/<service>/guides/<feature>-guide.md` | Tutorial or guide for someone who uses the feature. ADRs go in `docs/architecture/adr/`. |
| **TEST** | a "Testing" section in the IMP's reference file, or `docs/<service>/testing/` | How to run the tests and what they cover, if needed. |

Because every feature has its own file per role, IMP and DOC never edit the same file.

Rules for everyone:
- Write **only in your own folder** and your own files.
- **Do not edit `mkdocs.yml`.** The menu is built from the folders, so a new file or folder appears by itself. Number prefixes (`01-`, `02-`) control the order.
- Only Markdown (`.md`) files under `docs/` are published (`docs/templates/` is excluded).
- Use **relative links** (`[x](../guides/02-export-guide.md)`), never full URLs to the site. A link to a missing file **fails the build**.
- Available: tables, admonitions (`!!! note`), highlighted code blocks, Mermaid diagrams, and OpenAPI files: `<swagger-ui src="../../api/my-service.yaml"/>` (from `reference/` or `guides/`, the path goes two levels up).

### 3. Typical scenario A: Feature 47 IMP (`feat/obj3/analytics-export`)

Joel is the IMP of Feature 47. His first deliverable is the contract `docs/api/analytics-export.yaml`.

1. **Day 1, the stub.** He copies `docs/templates/imp-technical-doc.md` to `docs/analytics/reference/export.md`, fills "Purpose" and "API", and embeds the contract with `<swagger-ui src="../../api/analytics-export.yaml"/>`.
2. **While coding.** Each time he adds something, the same PR gets the matching section: the job table in "Data model", environment variables in "Configuration", the error codes in "Errors", the commands in "Run and test locally". The PR template line "docs/ updated if behaviour or endpoints changed" is ticked because it is true.
3. **Preview and check.** `mkdocs serve`, then `mkdocs build --strict` before pushing.
4. **PR.** Code and `reference/export.md` go together to the module branch. CI runs the `docs` check because the PR touches `docs/`. The reviewer reads the technical page as part of the review.
5. **Hand-off.** The "Related" section links the DOC person's guide, so readers can go from reference to tutorial.

### 4. Typical scenario B: Feature 47 DOC (`docs/obj3/export-guide`)

Amina has claimed `47/DOC`.

1. **Claim and branch.** Discussion `claim: 47/DOC by amina`, then `git switch -c docs/obj3/amina/export-guide upstream/main` in her fork.
2. **Read** the IMP's `reference/export.md` and the contract first; the guide must agree with them.
3. **Create** `docs/analytics/guides/02-export-guide.md`: how to get a heatmap and a PDF report, step by step, with example requests. Link to the reference page with a relative link.
4. **Draw the flow** (create job, poll, download) as a Mermaid block.
5. **Preview and check** with `mkdocs serve` and `mkdocs build --strict`.
6. **Commit and push.** `docs(analytics): add export guide` with the `Objective: 3` footer; open the PR against the module branch, with identity in the description and in a comment.
7. **CI runs** only because the PR changes `docs/`. Green: the site builds. Red: read the error in the run, fix, push again.
8. **Review and merge**, then **Read the Docs rebuilds** `main` through the webhook. If that build fails, the previous version of the site stays online and the error shows on the Read the Docs "Builds" page.
9. **Check the live page** and confirm the page and diagram look right.

### 5. What happens when you push

| Action | What runs | Result |
|---|---|---|
| Push to your fork branch | Nothing on upstream | Nothing public changes |
| Open or update a PR that changes `docs/`, `mkdocs.yml` or `.readthedocs.yaml` | `docs` workflow (`mkdocs build --strict`) | Green or red check on the PR |
| Open a PR that changes only code | Nothing from the docs workflow | No docs check |
| Merge into `main` | Read the Docs build (webhook) | Public site updated, or build error shown on Read the Docs |

### 6. Common problems

| Message or symptom | Cause and fix |
|---|---|
| `contains a link 'x.md', but the target ... is not found` | Wrong relative path or file name. Remember `reference/` and `guides/` are one level down. |
| `Aborted with N warnings in strict mode` | Every warning is an error under `--strict`. Fix the listed warnings. |
| My page is not in the menu | It is not under `docs/`, or not `.md`, or it is in `docs/templates/`. |
| Menu order is wrong | Prefix the file names with `01-`, `02-`. |
| Diagram shows as plain text | The block must start with three backticks and the word `mermaid`; the script is loaded from `unpkg.com`, so it needs access to it. |
| OpenAPI page shows an error | The file and any file it references with `$ref` must be in `docs/api/` together, and the `src` path must go up two levels from `reference/`. |

### 7. Before you open your PR

- [ ] Files only in my own folder; `mkdocs.yml` not touched
- [ ] IMP: the technical page is in the same PR as the code and every template section is filled (or "N/A" with a reason)
- [ ] `mkdocs build --strict` passes on my machine
- [ ] I opened the page in `mkdocs serve` and read it once
- [ ] Relative links; no full URLs to the site
- [ ] PR description and comment carry my identity (name, matricule, username, feature/role)

