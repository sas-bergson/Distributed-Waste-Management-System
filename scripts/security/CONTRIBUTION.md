# Feature 9: Security scanning — implementation specification

| Field | Value |
|-------|-------|
| Student | LEKEANYI KERRING ATABONG |
| Matriculation number | ICTU20241839 |
| GitHub | [lekeanyiKerring](https://github.com/lekeanyiKerring) |
| Module | Group 1 — Platform, Feature 9, IMP only |
| Claim | [Discussion #168](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/168) |
| Working branch | `feat/chore/lekeanyi-kerring-atabong/sast-dast` |

## Problem and intended result

The upstream baseline contains contribution instructions but no security
workflow. Python services and TypeScript services therefore have no automated
security analysis at this baseline. This contribution adds static analysis and
a separately requested dynamic baseline scan, with reports reviewers can inspect.
Tool failures and findings must not be interpreted as a clean scan.

This is CI infrastructure supporting all three application objectives. Its
direct traceability is `chore`; it does not implement an application feature.

## Scope and ownership

| File | Responsibility |
|------|----------------|
| `.github/workflows/security-scanning.yml` | CI triggers, scanner execution, report artifacts and cleanup |
| `scripts/security/scan_policy.py` | Source discovery, local target validation and report gates |
| `scripts/security/test_scan_policy.py` | Implementer unit tests for those gates |
| `scripts/security/CONTRIBUTION.md` | Implementation scope, acceptance criteria and handoff |

This specification covers implementation behavior, operating prerequisites and
unit-test evidence. Independent integration and application security testing are
separate acceptance activities.
No service endpoint, database, palette, deployment service or package manager is
introduced. The workflow uses YAML and Bash; the report policy uses Python 3.11.
CodeQL supports both Python and JavaScript/TypeScript source when present.

## Unit-test ownership and handoff

LEKEANYI KERRING ATABONG (ICTU20241839, @lekeanyiKerring) is the Feature 9 IMP
module owner. The implementation and its unit tests remain in this submission,
as specified by the catalogue's IMP role. AI assistance is disclosed below.

| Scope | Owner | Verification boundary |
|-------|-------|-----------------------|
| Workflow and `scan_policy.py` | Feature 9 IMP | Scanner execution, report handling and target validation |
| `scripts/security/test_scan_policy.py` | Feature 9 IMP | Unit tests using temporary files, synthetic reports and CLI error cases |
| Independent scanner integration and end-to-end suite | Feature 9 TEST | Actual scanner detections, workflow integration, application targets and cleanup |

The TEST role can use the public CLI commands `languages`, `target`, `sarif` and
`zap` as integration boundaries. Its suite should verify observable outcomes
independently, without moving or duplicating the implementer's unit tests. Changes
to those commands or report handling should be coordinated through the Feature 9
PR discussion. Coordination with a TEST owner remains pending until one is
identified; this contribution claims IMP only.

## Execution and decisions

1. Pull requests run policy unit tests and Bandit, then CodeQL for languages
   discovered under `services/`, `frontend/`, `simulator/` and `scripts/`.
   TypeScript discovery includes `.ts`, `.tsx`, `.mts` and `.cts` files.
   Generated dependency/build directories are excluded within the repository;
   a parent directory's name does not suppress the repository's source files.
2. Bandit scans first-party Python source. Every finding blocks the job; there
   are no blanket severity exemptions or pre-approved suppressions.
3. CodeQL runs `security-extended`, produces SARIF and blocks any returned
   finding. Missing reports, malformed reports and failed analysis invocations
   also block. Error-level execution or configuration notifications block even
   when an invocation reports success. Informational diagnostics are permitted.
   A suppressed result still blocks this conservative initial gate.
4. SARIF is retained as a downloadable artifact instead of uploaded to GitHub
   code scanning. This avoids requiring a writable security-events token for
   pull requests from forks. Repository-wide branch protection remains a
   maintainer setting; this PR cannot make checks mandatory by itself.
5. DAST runs only through a manual dispatch with `run_dast=true`. Set the
   repository variable `SECURITY_DAST_TARGET` to an explicit loopback origin,
   for example `http://127.0.0.1:8080`, matching the Compose published port.
   Remote hosts, credentials, paths, queries, fragments and invalid ports are
   rejected before starting containers. No public or production target is used.
6. DAST builds `docker-compose.yml` in a distinct `dwms-security` project,
   waits for container health and HTTP readiness, then runs the pinned ZAP
   baseline image on the Linux runner's host network. The default one-minute
   spider and passive scan are used; an active attack scan is not enabled.
7. ZAP exits 1 (FAIL), 2 (WARN) and 3 (tool error) all block. A successful exit
   with report alerts also blocks. No scanned sites or missing JSON blocks.
   Cleanup removes this job's Compose containers and temporary volumes even
   after a failed scan. Synthetic data is required for this disposable stack.

Compared with a single scanner, Bandit provides a quick Python check while
CodeQL covers Python and TypeScript with data-flow analysis. Compared with
automatic deployment during untrusted PR execution, manual local DAST avoids
deployment credentials and scanning a shared environment. This costs an explicit
maintainer action and does not establish authenticated or tenant-aware coverage.

## Acceptance criteria and evidence

| Criterion | Verification |
|-----------|--------------|
| Claim identifies one module and student | Discussion #168, name and matricule above |
| Correct branch ancestry | Compare `upstream/main...HEAD` before publication |
| Findings block static analysis | Unit cases with finding-bearing SARIF; hosted scanner run still required |
| Tool failure is not success | Missing/invalid report and failed invocation unit cases |
| Both application languages supported | Discovery unit case with Python and TypeScript fixtures; actual extraction pending |
| DAST cannot select a remote target | Accepted/rejected target unit cases |
| ZAP warnings and errors block | Separate unit cases for exits 1, 2, 3 and contradictory reports |
| Workflow syntax and action inputs valid | Actionlint against the workflow |
| Python style, types and security checked | Ruff, mypy and Bandit against implementation |
| Reports survive failed gates | `always()` artifact steps; hosted execution still required |

Local reviewer commands from the repository root:

```bash
python -m unittest discover -s scripts/security -p 'test_*.py' -v
python scripts/security/scan_policy.py languages .
python scripts/security/scan_policy.py target http://127.0.0.1:8080
ruff check --isolated --select E,F,I,UP,B --target-version py311 scripts/security
ruff format --isolated --check scripts/security
mypy --strict scripts/security/scan_policy.py
bandit -r scripts/security -x scripts/security/test_scan_policy.py
actionlint .github/workflows/security-scanning.yml
```

## Prerequisites and limits before requesting merge

- Feature 2 is the catalogue dependency. The baseline has no CI implementation
  and no `docs/architecture/ready-set.md`. Resolve dependency readiness before
  enabling the workflow as a required integration check.
- This CI-only feature adds no HTTP interface or application contract change.
- The baseline has no Compose application. A manual DAST request currently
  fails its prerequisite check. Actual ZAP and application CodeQL runs remain
  required after the dependent application artifacts are available.
- Running DAST requires Docker Engine with Compose v2 on a Linux runner. Local
  report-policy fixtures verify the gates rather than scanner detection efficacy.
- DAST is unauthenticated and bounded in duration. A clean report does not prove
  absence of vulnerabilities, authorization correctness or complete endpoint
  coverage. Independent Feature 9 TEST work should exercise real scanner
  detections, controlled vulnerable fixtures and authenticated coverage.
- Review actual hosted scanner results and artifacts before requesting merge.

## AI assistance and credit

OpenAI Codex assisted implementation, unit tests and this specification. Local
validation results and outstanding integration checks are recorded separately.

Tool references: [CodeQL Actions](https://github.com/github/codeql-action),
[Bandit](https://bandit.readthedocs.io/), and
[ZAP baseline behavior](https://www.zaproxy.org/docs/docker/baseline-scan/).
