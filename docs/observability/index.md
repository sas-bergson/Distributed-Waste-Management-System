# Observability Stack

**Group 1 (Platform):** Feature 4 · **Last updated:** 2026-12-13

The DWMS observability stack monitors the health, request throughput, error rates, and latency of all platform microservices using **Prometheus** (`v2.54.1`) for metrics scraping and alerting, paired with **Grafana** (`11.2.2`) for pre-provisioned dashboards.

!!! info "Implementation alignment"
    This section documents the Prometheus and Grafana stack implemented in **4/IMP** ([PR #188](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/188)) under `infrastructure/observability/`. Where upstream service `/metrics` endpoints or Compose networks are still being finalized across open PRs, those gaps are explicitly noted.

## Architecture Overview

```mermaid
flowchart LR
    subgraph Services ["DWMS Services (dwms-net)"]
        GW["gateway:8000<br/>(platform)"]
        LOC["locations:8001<br/>(obj1)"]
        MAP["map:8002<br/>(obj2)"]
        REQ["requests:8003<br/>(obj3)"]
        RT["realtime:8004<br/>(obj3)"]
        NTF["notifications:8005<br/>(obj3)"]
    end

    subgraph Observability ["Observability Stack"]
        PROM["Prometheus v2.54.1<br/>127.0.0.1:9090<br/>scrape every 15s"]
        RULES["Alert Rules<br/>alerts.yml"]
        GRAF["Grafana 11.2.2<br/>localhost:3002<br/>dwms-overview"]
    end

    GW & LOC & MAP & REQ & RT & NTF -->|GET /metrics| PROM
    RULES -->|evaluated every 15s| PROM
    PROM -->|datasource uid: dwms-prometheus| GRAF
```

## Module Ownership (Feature 4)

| Role | Branch | Folder / Deliverable | Status |
|---|---|---|---|
| **4/IMP** | `feat/chore/prom-grafana` | `infrastructure/observability/` ([PR #188](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/188) by `@Sirchella`) | Peer-approved (open) |
| **4/DOC** | `docs/chore/observability-guide` | [Observability Stack Guide](guides/observability-guide.md) (by `@AwalCodes`) | In progress |
| **4/TEST** | `test/chore/metrics-visible` | Automated config and runtime verification tests ([Discussion #269](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/269)) | Open for claim |

## Pages in This Section

- **[Observability Stack Guide](guides/observability-guide.md)** — Complete operator and developer guide covering Prometheus scrape targets, alert rules, Grafana provisioning, local startup, verification steps, and troubleshooting.

## Related Documentation

- [Documentation contribution policy](../CONTRIBUTING-docs.md) — rules for writing, previewing, and validating DWMS documentation.
- [DWMS Overview](../index.md) — platform architecture and project objectives.
