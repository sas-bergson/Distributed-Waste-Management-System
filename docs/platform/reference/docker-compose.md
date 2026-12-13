# Technical Reference: docker-compose.yml (dwms)

!!! note "Compose layout scope (PR #97)"
    This reference documents the Docker Compose layout proposed in **PR #97** (`name: dwms`, bridge network `dwms`, and three separate PostGIS containers: `locations-db`, `requests-db`, and `analytics-db`). Note that `.env.example` uses a single PostgreSQL database with schemas, and **PR #145** uses the `dwms-net` network. If a different Compose layout lands on `main`, this page will be updated to match.

## 1. Overview

This file defines the **Distributed Waste Management System** stack (`name: dwms`) on the `dwms` bridge network. Application services are grouped under the `application` profile so they only start when explicitly enabled, while infrastructure services (`*-db`, `redis`, `mosquitto`) and their named volumes manage persistence and environment health.

## 2. Application Services (`profiles: [application]`)

| Service | Default Image | Internal / Exposed Port | Dependencies (`service_healthy`) | Role and Key Variables |
| :--- | :--- | :--- | :--- | :--- |
| `gateway` | `dwms/gateway:local` | `8080` (`${GATEWAY_PORT:-8080}:8080`) | `locations`, `map`, `requests`, `realtime` | API entry point, JWT (`JWT_SECRET`, `JWT_ALGORITHM`, TTL), `CORS_ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MINUTE`, routing to microservices (`8001` to `8004`), and `/healthz` check via Node. |
| `locations` | `dwms/locations:local` | `8001` | `locations-db`, `mosquitto` | Location ingestion and management (`postgresql+asyncpg` on `locations-db`, `locations` schema), MQTT subscription (`MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC_BINS`, `MQTT_CLIENT_ID`), and `/healthz` check. |
| `map` | `dwms/map:local` | `8002` | `redis` | Map generation and caching (`REDIS_URL`, `MAP_CACHE_TTL_SECONDS`, `PALETTE_CONFIG_PATH`, `MAP_TILE_SOURCE_URL`, center/zoom, `MAP_MAX_FEATURES_PER_QUERY`), and `/healthz` check. |
| `requests` | `dwms/requests:local` | `8003` | `requests-db` | SPF request management (`postgresql+asyncpg` on `requests-db`, `requests` schema), `SPF_*` settings (`SPF_CONTACT_EMAIL`, `SPF_WEBHOOK_URL`, `SPF_DEFAULT_SLA_HOURS`), and `/healthz` check. |
| `realtime` | `dwms/realtime:local` | `8004` (`${REALTIME_PORT:-8081}:8004`) | `redis` | Real-time broadcast connected to Redis (`REDIS_URL` / `REDIS_HOST` / `REDIS_PORT` / `REDIS_DB`) and `/healthz` check via Node. |
| `notifications` | `dwms/notifications:local` | None exposed | `redis` | Notification delivery (`EMAIL_PROVIDER`, `SMTP_*` settings, `SMS_PROVIDER`, `SMS_API_KEY`) and queue/state via `REDIS_URL`. |
| `analytics` | `dwms/analytics:local` | `8006` | `analytics-db` | Analytics processing (`postgresql+asyncpg` on `analytics-db`, `analytics` schema) and `/healthz` check via Python (`urllib.request`). |

## 3. Infrastructure, Persistence, and Network

- **Geospatial databases (`postgis/postgis:16-3.4`):** `locations-db`, `requests-db`, and `analytics-db` initialize `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`, mount their dedicated volumes on `/var/lib/postgresql/data`, and verify readiness with `pg_isready`.
- **Cache (`redis:7.4-alpine`):** `redis` starts with `redis-server --appendonly yes`, persists data on `/data` (`redis-data`), and responds to `redis-cli ping`.
- **MQTT broker (`eclipse-mosquitto:2.0.20`):** `mosquitto` persists `/mosquitto/data` (`mosquitto-data`) and `/mosquitto/log` (`mosquitto-log`), with a healthcheck on port `1883` (`$SYS/broker/uptime`).
- **Volumes and network:** Named volumes `locations-db-data`, `requests-db-data`, `analytics-db-data`, `redis-data`, `mosquitto-data`, and `mosquitto-log` attached to the `dwms` bridge network, with `restart: unless-stopped` on services.

## 4. Usage Notes and Best Practices

- **Enabling the application profile:** Run `docker compose --profile application up -d` to start the application services in addition to the infrastructure stack.
- **Secrets and variables:** Override default placeholder values (`change-me-...`) using environment variables or a local, uncommitted `.env` file.
- **Compose file hygiene:** Verify in the full file that no environment key is duplicated (for example `MQTT_HOST` or `REDIS_URL` in diffs) so one entry does not overwrite another.
