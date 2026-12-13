# Feature 9 - security scanning implementation

| Field | Value |
|-------|-------|
| Student | LEKEANYI KERRING ATABONG |
| Matriculation number | ICTU20241839 |
| GitHub | @lekeanyiKerring |
| Module | Group 1 - Platform, Feature 9 / IMP |
| Claim | [Discussion #168](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/168) |
| Upstream module | `feat/chore/sast-dast` |
| Working branch | `feat/chore/lekeanyi-kerring-atabong/sast-dast` |

## Scope and ownership

Adds CI security checks for Python and TypeScript, plus a manually requested ZAP
baseline scan of a disposable local Compose application. Findings and scanner
errors block the corresponding check. The objective is `chore`.

| File | Responsibility |
|------|----------------|
| `.github/workflows/security-scanning.yml` | Triggers, pinned scanners, artifacts and cleanup |
| `scan_policy.py` | Language discovery, loopback-target validation and report gates |
| `test_scan_policy.py` | Implementer unit tests using temporary files and synthetic reports |
| `CONTRIBUTION.md` | Operating requirements and verification commands |

The IMP owner maintains this implementation and its unit tests. Feature 9 TEST
owns independent scanner integration and end-to-end coverage. The integration
boundaries are the CLI commands `languages`, `target`, `sarif` and `zap`.
Coordination remains pending until a TEST owner is identified.

## Operating policy

1. PRs run unit tests, Ruff, strict mypy and Bandit. CodeQL security-extended
   queries cover discovered Python and JavaScript/TypeScript source under
   `services/`, `frontend/`, `simulator/` and `scripts/`. TypeScript discovery
   includes `.ts`, `.tsx`, `.mts` and `.cts`; dependency/build exclusions are
   relative to the repository root.
2. Bandit and SARIF findings block. Missing or malformed reports, failed
   invocations and error-level execution/configuration notifications also block.
   Informational SARIF diagnostics are allowed. No blanket exemptions are defined.
3. Actions and the ZAP image are pinned. Repository permissions are read-only;
   CodeQL SARIF is saved as an artifact without uploading to code scanning.
   Bandit JSON, CodeQL SARIF and ZAP JSON/HTML are retained for seven days.
4. DAST requires manual dispatch with `run_dast=true`, Docker with Compose v2,
   a runnable root `docker-compose.yml` and synthetic data. Set repository variable
   `SECURITY_DAST_TARGET` to the published HTTP loopback origin, for example
   `http://127.0.0.1:8080`. Credentials, remote hosts, paths, queries and fragments
   are rejected. An initial loopback target is not a network egress sandbox.
5. DAST starts the `dwms-security` Compose project, waits for container and HTTP
   readiness, then runs a one-minute ZAP spider and passive baseline scan.
   ZAP exits 1, 2 and 3, report alerts, absent sites and missing JSON all block.
   The cleanup step removes the scan project's containers and temporary volumes.
   Job timeouts bound execution; no production deployment credentials are used.

Bandit provides a quick Python check; CodeQL covers both project languages.
Separate manual DAST avoids deploying untrusted PR code to a shared environment.
It is unauthenticated and time-bounded, so it does not establish complete endpoint,
identity or tenant-isolation coverage.

## Verification

Run from the repository root with the pinned tool versions in the workflow:

```bash
python -I -S -m unittest discover -s scripts/security -p 'test_*.py' -v
python scripts/security/scan_policy.py languages .
ruff check --isolated --select E,F,I,UP,B --target-version py311 scripts/security
ruff format --isolated --check scripts/security
mypy --strict scripts/security/scan_policy.py
bandit -r scripts/security -x scripts/security/test_scan_policy.py
actionlint -shellcheck= .github/workflows/security-scanning.yml
```

All 22 unit tests and local checks passed. [Fork run 47711820026](https://github.com/lekeanyiKerring/Distributed-Waste-Management-System/actions/runs/47711820026)
passed policy and Python CodeQL checks for `34ee480`; its downloaded reports had
zero findings and scanner errors. DAST was skipped, and application TypeScript
extraction remains unverified. Optional ShellCheck integration was not run.

## Integration requirements

Confirm Feature 2 readiness and the generated ready-set entry. The module baseline
has no runnable Compose application, so application DAST and cleanup verification
remain pending. No HTTP contract is changed; the initial IMP OpenAPI artifact
requirement still needs maintainer clarification. Upstream PR CI is distinct from
fork CI and remains to be verified before requesting merge.

## AI assistance

OpenAI Codex assisted implementation, unit tests and this specification. Verification
and remaining limits are stated above. Tool references: [CodeQL Action](https://github.com/github/codeql-action),
[Bandit](https://bandit.readthedocs.io/) and [ZAP baseline](https://www.zaproxy.org/docs/docker/baseline-scan/).
