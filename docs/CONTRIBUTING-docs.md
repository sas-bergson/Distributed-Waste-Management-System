# Documentation contribution policy

This project uses Markdown, MkDocs, and Read the Docs (RTD). Documentation is part of the deliverable: when a change affects user-visible behavior, APIs, configuration, operations, architecture, or testing, update the relevant documentation in the same pull request as the change.

## Where documentation lives

Only content under `docs/` is published. Add or update pages in the existing area that best fits the subject:

| Content | Location |
|---|---|
| Service or feature reference | `docs/<service>/reference/` |
| User and developer guides | `docs/<service>/guides/` |
| OpenAPI specifications | `docs/api/` |
| Architecture decision records | `docs/architecture/adr/` |
| Operational procedures | `docs/runbooks/` |

For a new service or documentation area, create a focused folder with an `index.md` landing page. Keep page and asset names descriptive and use lowercase kebab-case. Navigation is generated from the `docs/` folder tree; do not add a `nav` section to `mkdocs.yml` just to register a page. Files in `docs/templates/` are excluded from the published site and are for contributors to copy as a starting point.

## Content and quality standards

- Write for the page's intended reader. State prerequisites and expected outcomes for procedures; document behavior and limitations rather than promises.
- Keep instructions consistent with the current code and configuration. Verify commands, API examples, configuration keys, and version requirements against the project.
- Use clear headings in a logical hierarchy, concise paragraphs, descriptive link text, and relative links for pages and assets within this repository.
- Add meaningful alternative text for informative images. Use fenced, language-labelled code blocks for examples; use Mermaid fenced blocks for diagrams where useful.
- Do not include credentials, tokens, private personal information, or real sensitive operational data. Use clearly fictional example values.
- Keep changes focused. Coordinate with the relevant maintainers when changing shared or service-owned pages; do not leave affected documentation stale when implementation changes.

For implementation references, start from `docs/templates/imp-technical-doc.md` and cover the feature's purpose, design, interfaces, data, configuration, errors, how to run and test it, and known limitations as applicable.

### OpenAPI specifications

Store specifications under `docs/api/` and embed them in a page with the Swagger UI tag. Paths in the tag are relative to the page:

```html
<swagger-ui src="../../api/my-service.yaml"/>
```

Keep files referenced with `$ref` together unless the reference is intentionally configured otherwise.

## Validate changes locally

Install the documentation dependencies and build with the same strict check used by CI:

```bash
python -m pip install -r docs/requirements.txt
mkdocs build --strict
```

To preview edits while writing, run `mkdocs serve` and open <http://127.0.0.1:8000>. Resolve all build warnings, missing pages, broken links, and configuration errors before requesting review.

## CI and Read the Docs publishing

The `docs` GitHub Actions workflow runs for pull requests and pushes to `main` that change `docs/**`, `mkdocs.yml`, `.readthedocs.yaml`, or the workflow itself. It installs the pinned documentation dependencies, runs `mkdocs build --strict`, and uploads the built site as an artifact. It can also be started manually with `workflow_dispatch`.

Keep documentation changes under `docs/` so they match the workflow's path filter. The pull request check must pass before merge. After a merge to `main`, Read the Docs rebuilds and publishes the configured site; check the RTD build result if a documentation change does not appear online. Changes to files outside the workflow's path filter do not, by themselves, run the docs check.
