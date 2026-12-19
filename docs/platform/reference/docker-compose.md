# Docker Compose Reference (`dwms`)

Reference for the `dwms` Docker Compose configuration in `#97` (`docker-compose.yml` and `.env.example`), covering all 13 services, ports, dependencies, healthchecks, volumes, and environment variables.

## Compose Runtime & Database Notes

- **Three isolated PostgreSQL + PostGIS containers:** `docker-compose.yml` defines dedicated database services (`locations-db`, `requests-db`, and `analytics-db`), and builds a service-specific `DATABASE_URL` for `locations`, `requests`, `analytics`, and `analytics-poller` using `LOCATIONS_POSTGRES_HOST`, `REQUESTS_POSTGRES_HOST`, and `ANALYTICS_POSTGRES_HOST`. None of the database containers publish host ports.
- **Native development vs. Compose in `.env.example`:** `.env.example` provides `localhost` DSNs for `locations` and `requests` (`LOCATIONS_DATABASE_URL` and `REQUESTS_DATABASE_URL`), not for `analytics`. Meanwhile, `MQTT_HOST` (`mosquitto`) and `REDIS_HOST` (`redis`) in `.env.example` default to Compose service names (while `REDIS_URL` defaults to `redis://localhost:6379/0` and Compose overrides `REDIS_URL` with `REDIS_HOST` and `REDIS_PORT`).

## Services & Runtime Behavior

### Application Services (`profile: application`)

Application services are gated behind the `application` profile (`docker compose --profile application up`) and default to `dwms/<service>:local` images, overridable via environment variables:

| Service | Default Image (Override Var) | Internal Port | Host Port | Depends On | Healthcheck |
|---|---|---|---|---|---|
| `gateway` | `dwms/gateway:local` (`GATEWAY_IMAGE`) | `8080` | `${GATEWAY_PORT:-8080}:8080` | `locations`, `map`, `requests`, `realtime` (healthy) | HTTP `/healthz` |
| `locations` | `dwms/locations:local` (`LOCATIONS_IMAGE`) | `8001` | None | `locations-db`, `mosquitto` (healthy) | HTTP `/healthz` |
| `map` | `dwms/map:local` (`MAP_IMAGE`) | `8002` | None | `redis` (healthy) | HTTP `/healthz` |
| `requests` | `dwms/requests:local` (`REQUESTS_IMAGE`) | `8003` | None | `requests-db` (healthy) | HTTP `/healthz` |
| `analytics` | `dwms/analytics:local` (`ANALYTICS_IMAGE`) | `8006` | None | `analytics-db` (healthy) | HTTP `/healthz` |
| `analytics-poller` | `dwms/analytics:local` (`ANALYTICS_IMAGE`) | None | None | `analytics-db` (healthy) | Disabled (`disable: true`) |
| `realtime` | `dwms/realtime:local` (`REALTIME_IMAGE`) | `8004` | `${REALTIME_PORT:-8081}:8004` | `redis` (healthy) | HTTP `/healthz` |
| `notifications` | `dwms/notifications:local` (`NOTIFICATIONS_IMAGE`) | None | None | `redis` (healthy) | None configured |

### Infrastructure Services (Always Started)

Infrastructure services use fixed container images (no image-override environment variables) and do not publish host ports:

| Service | Fixed Image | Internal Port | Host Port | Healthcheck | Role |
|---|---|---|---|---|---|
| `locations-db` | `postgis/postgis:16-3.4` | `5432` | None | `pg_isready` | Dedicated PostGIS database for `locations` |
| `requests-db` | `postgis/postgis:16-3.4` | `5432` | None | `pg_isready` | Dedicated PostGIS database for `requests` |
| `analytics-db` | `postgis/postgis:16-3.4` | `5432` | None | `pg_isready` | Dedicated PostGIS database for `analytics` and `analytics-poller` |
| `redis` | `redis:7.4-alpine` | `6379` | None | `redis-cli ping` | Viewport cache (`map`) and pub/sub (`realtime`, `notifications`) |
| `mosquitto` | `eclipse-mosquitto:2.0.20` | `1883` | None | `mosquitto_sub` (`$SYS/broker/uptime`) | MQTT broker for bin telemetry |

## Volumes & Network

- **Named volumes mounted on stateful containers:**
  - `locations-db-data` -> `/var/lib/postgresql/data` (`locations-db`)
  - `requests-db-data` -> `/var/lib/postgresql/data` (`requests-db`)
  - `analytics-db-data` -> `/var/lib/postgresql/data` (`analytics-db`)
  - `redis-data` -> `/data` (`redis`, with `--appendonly yes`)
  - `mosquitto-data` -> `/mosquitto/data` and `mosquitto-log` -> `/mosquitto/log` (`mosquitto`, no config volume)
- **Compose network (`dwms`):** All 13 services attach to the `dwms` bridge network and communicate internally by service DNS name.

## Environment Variables

- **Authentication & Gateway (`RS256` / JWKS):** `JWT_ALGORITHM` (`RS256`), `JWT_PRIVATE_KEY_PATH`, `JWT_PUBLIC_KEY_PATH`, `JWT_KEY_ID`, `JWT_ISSUER`, `JWT_AUDIENCE`, `JWT_ACCESS_TOKEN_TTL_MINUTES` (`15`), `JWT_REFRESH_TOKEN_TTL_DAYS` (`7`), `CORS_ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MINUTE` (`120`). Downstream services (`locations`, `analytics`) verify tokens using `AUTH_JWKS_URL` (`http://gateway:8080/.well-known/jwks.json`), and `analytics-poller` receives `ANALYTICS_LOCATIONS_TOKEN` passed into the container as `LOCATIONS_TOKEN`.
- **Database & Schema Settings:** `POSTGRES_DB` (`dwms`), `POSTGRES_USER` (`dwms`), `POSTGRES_PASSWORD`, `LOCATIONS_POSTGRES_HOST` (`locations-db`), `REQUESTS_POSTGRES_HOST` (`requests-db`), `ANALYTICS_POSTGRES_HOST` (`analytics-db`), `LOCATIONS_DB_SCHEMA` (`locations`), `REQUESTS_DB_SCHEMA` (`requests`), `ANALYTICS_DB_SCHEMA` (`analytics`).
- **MQTT (`locations`):** `MQTT_HOST` (`mosquitto`), `MQTT_PORT` (`1883`), `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_TOPIC_BINS` (`dwms/bins/+/telemetry`), `MQTT_CLIENT_ID` (`locations-ingest`).
- **Map Settings (`map`):** `MAP_CACHE_TTL_SECONDS` (`15`), `PALETTE_CONFIG_PATH` (`/app/style/palette.json`), `MAP_TILE_SOURCE_URL` (`http://localhost:8085/tiles/{z}/{x}/{y}.pbf`), `MAP_DEFAULT_CENTER_LAT` (`0.0`), `MAP_DEFAULT_CENTER_LON` (`0.0`), `MAP_DEFAULT_ZOOM` (`12`), `REPORT_STALENESS_TTL_DAYS` (`7`), `MAP_MAX_FEATURES_PER_QUERY` (`2000`). Note that `MAP_TILE_SOURCE_URL` points to container-local `localhost`, and `docker-compose.yml` does not define a tile-server service.
- **SPF Settings (`requests`):** `SPF_CONTACT_EMAIL` (`spf@example.org`), `SPF_WEBHOOK_URL`, `SPF_DEFAULT_SLA_HOURS` (`48`).
- **Notifications (`notifications`):** `EMAIL_PROVIDER` (`console`), `SMTP_HOST`, `SMTP_PORT` (`587`), `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMS_PROVIDER` (`console`), `SMS_API_KEY`.
