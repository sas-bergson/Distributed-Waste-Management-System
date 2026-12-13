# Observability Stack Guide (Prometheus & Grafana)

**Feature:** 4 (Observability stack) · **Role:** 4/DOC · **Author:** Mohammad Awal Ibrahim (`@AwalCodes`)

This guide explains how to configure, launch, verify, and troubleshoot the DWMS **Prometheus** and **Grafana** observability stack defined under `infrastructure/observability/` in [PR #188](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/188).

---

## Purpose

The observability stack provides centralized time-series metrics collection, threshold alerting, and live service dashboards for the DWMS platform without modifying application service code:

- **Prometheus (`prom/prometheus:v2.54.1`)** scrapes `/metrics` endpoints every `15s`, retains 7 days of TSDB data, and evaluates service health, error-rate, and latency alert rules.
- **Grafana (`grafana/grafana:11.2.2`)** exposes a pre-provisioned `DWMS Service Overview` dashboard (`dwms-overview`) backed by Prometheus with zero manual UI setup.

---

## Before You Start

Ensure you have the following prerequisites:

- **Docker Engine 24+** with **Compose v2** (`docker compose`).
- The **DWMS external Docker network (`dwms-net`)** created (either already running from the platform Compose stack in `#145`, or created manually before starting observability containers).
- A **Grafana admin password** exported in your shell environment (`GF_SECURITY_ADMIN_PASSWORD`). Grafana intentionally refuses to start if this variable is unset.

!!! warning "Security defaults"
    Never commit real passwords or `.env` files. Prometheus binds strictly to `127.0.0.1:9090` (localhost only), and Grafana disables self-registration (`GF_USERS_ALLOW_SIGN_UP="false"`) and blocks startup when `GF_SECURITY_ADMIN_PASSWORD` is empty.

---

## Stack Layout & Components

All observability manifests live under `infrastructure/observability/`:

| File | Purpose |
|---|---|
| `infrastructure/observability/prometheus/compose.yml` | Runs `prom/prometheus:v2.54.1` on `127.0.0.1:9090`, 7-day TSDB retention (`--storage.tsdb.retention.time=7d`), healthcheck on `/-/healthy`. |
| `infrastructure/observability/prometheus/prometheus.yml` | Global `15s` scrape/evaluation intervals, `/etc/prometheus/alerts.yml` reference, and 7 scrape jobs. |
| `infrastructure/observability/prometheus/alerts.yml` | Alerting rules in group `dwms-service-health`. |
| `infrastructure/observability/grafana/compose.yml` | Runs `grafana/grafana:11.2.2` on port `3002:3000`, healthcheck on `/api/health`, persistent `grafana-data` volume. |
| `infrastructure/observability/grafana/provisioning/datasources/prometheus.yml` | Auto-provisions default Prometheus datasource (`uid: dwms-prometheus`) pointing to `http://prometheus:9090`. |
| `infrastructure/observability/grafana/provisioning/dashboards/provider.yml` | Loads JSON dashboards from `/var/lib/grafana/dashboards` into the `DWMS` folder (`allowUiUpdates: false`). |
| `infrastructure/observability/grafana/dashboards/dwms-overview.json` | Defines the 4-panel `DWMS Service Overview` dashboard (`uid: dwms-overview`, `15s` refresh). |

---

## Prometheus Scrape Targets

`prometheus.yml` configures `scrape_interval: 15s` and `evaluation_interval: 15s`, scraping `/metrics` across Prometheus itself and the six core DWMS services on `dwms-net`:

| Job name | Target (`host:port`) | Metrics path | Objective label | Service role |
|---|---|---|---|---|
| `prometheus` | `localhost:9090` | `/metrics` (default) | — | Prometheus self-monitoring |
| `gateway` | `gateway:8000` | `/metrics` | `platform` | API Gateway (auth, rate limiting, routing) |
| `locations` | `locations:8001` | `/metrics` | `obj1` | Location Reporting Service |
| `map` | `map:8002` | `/metrics` | `obj2` | Map & Palette Service |
| `requests` | `requests:8003` | `/metrics` | `obj3` | SPF Request Lifecycle Service |
| `realtime` | `realtime:8004` | `/metrics` | `obj3` | WebSocket / SSE Real-Time Hub |
| `notifications` | `notifications:8005` | `/metrics` | `obj3` | Async Notification Worker |

!!! note "Compose & network alignment (`#145` vs `#97`)"
    The current scrape targets align with the `#145` Docker Compose layout (`dwms-net` external network and `gateway:8000`). If an alternative Compose definition using network `dwms` and `gateway:8080` is merged instead, `prometheus.yml` and both observability `compose.yml` files will be updated to match.

---

## Alert Rules

Rules are defined in `infrastructure/observability/prometheus/alerts.yml` under the `dwms-service-health` group:

| Alert | Severity | Condition (PromQL) | Pending (`for`) | Meaning |
|---|---|---|---|---|
| `DWMSServiceDown` | `critical` | `up == 0` | `1m` | A scraped job or instance has been unreachable for over 1 minute. |
| `DWMSHighErrorRate` | `warning` | `(sum by (job) (rate(http_requests_total{status=~"5.."}[5m])) / sum by (job) (rate(http_requests_total[5m]))) > 0.05` | `5m` | Service 5xx responses exceed 5% of total traffic over 5 minutes. |
| `DWMSHighLatencyP99` | `warning` | `histogram_quantile(0.99, sum by (job, le) (rate(http_request_duration_seconds_bucket[5m]))) > 0.5` | `5m` | Service p99 request latency exceeds `500 ms` over 5 minutes. |

```mermaid
flowchart TD
    SCRAPE["Prometheus scrapes /metrics every 15s"] --> EVAL["Evaluate alerts.yml every 15s"]
    EVAL -->|"up == 0 for 1m"| A1["DWMSServiceDown (critical)"]
    EVAL -->|"5xx ratio > 5% for 5m"| A2["DWMSHighErrorRate (warning)"]
    EVAL -->|"p99 latency > 0.5s for 5m"| A3["DWMSHighLatencyP99 (warning)"]
    A1 & A2 & A3 --> UI["Visible in Prometheus /alerts UI"]
```

!!! info "Alertmanager status"
    Alerts are evaluated and visible in the Prometheus UI (`http://127.0.0.1:9090/alerts`). External Alertmanager notification routing (Slack, email, webhook) is left as a follow-up task.

---

## Grafana Provisioning & Dashboard

Grafana starts with read-only provisioning so dashboards and datasources are identical across every developer environment:

- **URL:** `http://localhost:3002` (container port `3000` mapped to host `3002`)
- **Datasource:** `Prometheus` (`uid: dwms-prometheus`, `isDefault: true`, `httpMethod: POST`, `timeInterval: 15s`)
- **Dashboard:** `DWMS Service Overview` (`uid: dwms-overview`, folder `DWMS`, `timezone: utc`, `refresh: 15s`)

### Dashboard Panels

| Panel ID | Title | Type | PromQL Expression |
|---|---|---|---|
| `1` | Service Up Status | `stat` | `up{job=~"gateway\|locations\|map\|requests\|realtime\|notifications"}` |
| `2` | Request Rate by Service (req/s) | `timeseries` | `sum by (job) (rate(http_requests_total[1m]))` |
| `3` | 5xx Error Rate by Service | `timeseries` | `sum by (job) (rate(http_requests_total{status=~"5.."}[5m]))` |
| `4` | p99 Request Latency (seconds) | `timeseries` | `histogram_quantile(0.99, sum by (job, le) (rate(http_request_duration_seconds_bucket[5m])))` |

---

## Steps: Validate and Run Locally

### 1. Ensure the shared network exists

If the core platform Compose stack is not already running, create `dwms-net` once:

```bash
docker network create dwms-net
```

### 2. Validate Compose and Prometheus configs before starting

Run syntax and rule checks from the repository root:

```bash
# Validate Prometheus Compose file
docker compose -f infrastructure/observability/prometheus/compose.yml config --quiet

# Validate Grafana Compose file (provide a non-empty password placeholder for config expansion)
GF_SECURITY_ADMIN_PASSWORD='<STRONG_LOCAL_ADMIN_PASSWORD>' \
  docker compose -f infrastructure/observability/grafana/compose.yml config --quiet

# Validate Prometheus scrape config and alert rules with promtool
docker run --rm --entrypoint promtool \
  -v "$PWD/infrastructure/observability/prometheus:/etc/prometheus:ro" \
  prom/prometheus:v2.54.1 check config /etc/prometheus/prometheus.yml

docker run --rm --entrypoint promtool \
  -v "$PWD/infrastructure/observability/prometheus:/etc/prometheus:ro" \
  prom/prometheus:v2.54.1 check rules /etc/prometheus/alerts.yml
```

### 3. Start Prometheus and Grafana

```bash
# Start Prometheus (bound to 127.0.0.1:9090)
docker compose -f infrastructure/observability/prometheus/compose.yml up -d

# Start Grafana on port 3002 (replace placeholder with a strong local password)
export GF_SECURITY_ADMIN_USER=admin
export GF_SECURITY_ADMIN_PASSWORD='<STRONG_LOCAL_ADMIN_PASSWORD>'
docker compose -f infrastructure/observability/grafana/compose.yml up -d
```

### 4. Stop the stack (cleanup)

```bash
docker compose -f infrastructure/observability/grafana/compose.yml down
docker compose -f infrastructure/observability/prometheus/compose.yml down
```

*(Add `-v` only if you intentionally want to wipe `prometheus-data` and `grafana-data` volumes.)*

---

## Verify

Check container health and HTTP readiness endpoints:

```bash
# 1. Confirm both containers report healthy
docker compose -f infrastructure/observability/prometheus/compose.yml ps
docker compose -f infrastructure/observability/grafana/compose.yml ps

# 2. Check Prometheus health endpoint
curl -sf http://127.0.0.1:9090/-/healthy && echo "Prometheus healthy"

# 3. Check Grafana health API
curl -sf http://127.0.0.1:3002/api/health
```

Expected verification results:

- Prometheus UI at <http://127.0.0.1:9090/targets> lists all 7 scrape jobs (`prometheus` shows `UP`; application services show `UP` once running on `dwms-net` and exposing `/metrics`).
- Prometheus Alerts UI at <http://127.0.0.1:9090/alerts> displays `DWMSServiceDown`, `DWMSHighErrorRate`, and `DWMSHighLatencyP99`.
- Grafana UI at <http://localhost:3002> loads the **DWMS Service Overview** dashboard under the **DWMS** folder without manual datasource setup.

---

## Current Limitations & Troubleshooting

### Services show `DOWN` / `DWMSServiceDown` fires on startup

- **Cause:** Application services do not yet expose `/metrics` with Prometheus instrumentation (`http_requests_total` with numeric `status` labels and `http_request_duration_seconds_bucket`), or the application stack is not running on `dwms-net`.
- **What happens:** Prometheus records `up == 0` for unreachable targets, triggering `DWMSServiceDown`, while Grafana request-rate, 5xx-rate, and p99-latency panels remain empty until services emit those metrics.

### Grafana container exits immediately with `GF_SECURITY_ADMIN_PASSWORD` error

- **Cause:** `GF_SECURITY_ADMIN_PASSWORD` is unset or empty.
- **Fix:** Export `GF_SECURITY_ADMIN_PASSWORD` in your shell or local `.env` before running `docker compose up -d`.

### `network dwms-net declared as external, but could not be found`

- **Cause:** The `dwms-net` bridge network has not been created yet.
- **Fix:** Start the platform Compose stack first, or run `docker network create dwms-net`.

### `analytics` service missing from targets and dashboard

- **Status:** Known gap documented in `infrastructure/observability/README.md`. The `analytics` service (Features 45–47) will be added to `prometheus.yml` and the `up{job=~...}` filter in `dwms-overview.json` once its port and `/metrics` endpoint are finalized.

---

## Related

- Implementation PR: [PR #188 — `feat(observability): add Prometheus and Grafana stack`](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/188)
- Open roles & coordination: [Discussion #269](https://github.com/sas-bergson/Distributed-Waste-Management-System/discussions/269)
- [Observability Stack Overview](../index.md)
- [Documentation contribution policy](../../CONTRIBUTING-docs.md)
