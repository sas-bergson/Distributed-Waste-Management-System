# Contributing to the docs

## Where to write

Every service or group has **one folder** under `docs/`, with one sub-folder per role, so nobody edits the same file:

```text
docs/analytics/
├── index.md          landing page of the folder (required)
├── reference/        IMP: technical reference, one file per feature (e.g. export.md)
└── guides/           DOC: tutorials, how-tos and ADR summaries, one file per feature
```

| Role | Writes in | What |
|---|---|---|
| **IMP** | `docs/<service>/reference/<feature>.md` | Technical page of the implementation: purpose, architecture, API, data model, configuration, errors, how to run and test, known gaps. Written with the code and **in the same PR as the code**. Start from `docs/templates/imp-technical-doc.md`. |
| **DOC** | `docs/<service>/guides/<feature>-guide.md` | Tutorial or guide for a reader who uses the feature. Decision records go in `docs/architecture/adr/`. |
| **TEST** | `docs/<service>/reference/` (a short "testing" section in the same file) or a `testing/` sub-folder | How to run the tests and what they cover, if needed. |

Rules for everyone:

- Write **only in your own folder** and your own files. Do not edit another group's files.
- Write Markdown (`.md`). Only files under `docs/` are published.
- Do **not** edit `mkdocs.yml`. The navigation is built from the folder tree: a new folder or file appears in the menu by itself. Prefix file names with numbers (`01-intro.md`) to control the order.
- Existing places stay as they are: OpenAPI files in `docs/api/`, decision records in `docs/architecture/adr/`, runbooks in `docs/runbooks/`.
- Use relative links (`[ADR](../../architecture/adr/0003-x.md)`). A link to a missing file fails the build.

## Showing an OpenAPI file

Put the file in `docs/api/` and add this line to a page (the path is relative to the page; from `docs/<service>/reference/x.md` it is two levels up):

```
<swagger-ui src="../../api/my-service.yaml"/>
```

If your file refers to another file with `$ref: './other.yaml'`, both files must be in the same folder.

## Code blocks and diagrams

Code blocks are highlighted, and Mermaid diagrams work in a fenced block that starts with three backticks and the word `mermaid`. The diagram script is loaded from `unpkg.com`, so a reader needs access to it to see the drawing.

## Preview on your machine

```bash
pip install -r docs/requirements.txt
mkdocs serve
```

Open <http://127.0.0.1:8000>. Run `mkdocs build --strict` before you push: it is the same check CI runs.

## What CI checks

The workflow `.github/workflows/docs.yml` runs on every pull request that changes `docs/`, `mkdocs.yml` or `.readthedocs.yaml`. It builds the site with `--strict`, so a broken link, a page that is not found, or an invalid config fails the check. After a merge, Read the Docs rebuilds and publishes the site.
