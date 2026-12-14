# Docker Compose Reference (`dwms`)

Reference for the local `dwms` Docker Compose deployment (`#97`, commit `01e92a7`), covering services, profiles, healthchecks, persistence, networking, and key environment variables.

## Database Scope & Compose Architecture (`#97`)

- **Isolated Compose databases & per-service `DATABASE_URL`:** Rather than a single shared database, Compose isolates data across dedicated PostgreSQL/PostGIS instances (`locations-db`, `requests-db`, `analytics-db`), with each service receiving its own `DATABASE_URL` pointing to its respective database host.
- **`.env.example` vs. Compose runtime:** `.env.example` separates native `localhost` connection URLs (for running services directly on the host) from Compose's isolated service hostnames (`locations-db`, `requests-db`, `analytics-db`), rather than defining a single shared Postgres database.
- **Scoped to PR #97:** This reference focuses on the `dwms` Compose stack in PR #97 (`01e92a7`) rather than the `dwms-net` layout in PR #145.

## Services & Runtime Behavior

| Service | Image / Override Var | Profile / Startup | Host Port | Healthcheck | Key Environment & Role |
| --- | --- | --- | --- | --- | --- |
| `gateway` | `GATEWAY_IMAGE` (pinned gateway image) | Application profile / depends on healthy dependencies | Published gateway port | Enabled | Uses `RS256` JWT signing/verification (key paths, key ID, issuer, audience, 15-min TTL) rather than a shared `JWT_SECRET` |
| `locations` | `LOCATIONS_IMAGE` (pinned locations image) | Application profile / depends on `locations-db` healthy | Published locations port | Enabled | Own `DATABASE_URL` (`locations-db`), `AUTH_JWKS_URL=http://gateway:8080/.well-known/jwks.json`, `MAP_TILE_SOURCE_URL` (defaults to `localhost:8085`; container-local unless overridden), MQTT / SPF vars |
| `requests` | `REQUESTS_IMAGE` (pinned requests image) | Application profile / depends on `requests-db` healthy | Published requests port | Enabled | Own `DATABASE_URL` (`requests-db`), auth / service integration vars |
| `analytics` | `ANALYTICS_IMAGE` (pinned analytics image) | Application profile / depends on `analytics-db` healthy | Published analytics port | Enabled | Own `DATABASE_URL` (`analytics-db`), `AUTH_JWKS_URL=http://gateway:8080/.well-known/jwks.json` |
| `analytics-poller` | Same analytics image (`ANALYTICS_IMAGE`) | Application profile / depends on `analytics-db` healthy | None (no host port) | Disabled | Runs migrations + poller loop; receives `ANALYTICS_LOCATIONS_TOKEN` passed as `LOCATIONS_TOKEN` |
| `locations-db` | `postgis/postgis:16-3.4` | Infrastructure / always | Host DB port (as configured) | Enabled (`pg_isready`) | Dedicated PostGIS database for `locations` |
| `requests-db` | `postgis/postgis:16-3.4` | Infrastructure / always | Host DB port (as configured) | Enabled (`pg_isready`) | Dedicated PostGIS database for `requests` |
| `analytics-db` | `postgis/postgis:16-3.4` | Infrastructure / always | Host DB port (as configured) | Enabled (`pg_isready`) | Dedicated PostGIS database for `analytics` |
| `redis` | `redis:7.4-alpine` | Infrastructure / always | Host Redis port (as configured) | Enabled (`redis-cli ping`) | Caching / ephemeral state |
| `mosquitto` | `eclipse-mosquitto:2.0.20` | Infrastructure / always | Host MQTT port (as configured) | Enabled | MQTT broker for telemetry/messaging |

## Volumes & Network

- **Named volumes mounted on services:** Named persistent volumes are mounted directly onto the respective stateful service containers (such as the `locations-db`, `requests-db`, `analytics-db`, `redis`, and `mosquitto` data/config mounts), rather than being "attached to" the network.
- **Compose network (`dwms`):** Containers communicate over the `dwms` network using service DNS names (`gateway`, `locations-db`, `requests-db`, `analytics-db`, `redis`, `mosquitto`).

## Configuration & Operational Notes

- **Image overrides:** Override default pinned images per service using environment variables (`GATEWAY_IMAGE`, `LOCATIONS_IMAGE`, `ANALYTICS_IMAGE`, and matching service/infrastructure image override vars) in `.env` or your shell.
- **Authentication (`RS256` & JWKS):** `gateway` is configured with `RS256` parameters (key paths, key ID, issuer, audience, and a 15-minute token TTL) instead of `JWT_SECRET`, while downstream services such as `locations` and `analytics` validate tokens via `AUTH_JWKS_URL=http://gateway:8080/.well-known/jwks.json`.
- **Map tile source & container-local default:** `MAP_TILE_SOURCE_URL` defaults to `localhost:8085`, which resolves inside the container/network namespace unless overridden for your environment.
- **Application profile & secrets:** Start application services alongside infrastructure services using `--profile application`, and keep real secrets or local keys out of tracked files.
