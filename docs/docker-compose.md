# Référence technique — docker-compose.yml (dwms)

## 1. Vue d'ensemble
Ce fichier définit la pile *Distributed Waste Management System* (name: dwms) sur le réseau bridge dwms. Les services applicatifs sont regroupés sous le profil application afin de ne démarrer que lorsqu'il est explicitement activé, tandis que les services d'infrastructure (*-db, redis, mosquitto) et leurs volumes nommés assurent la persistance et l'état de santé de l'environnement.

## 2. Services applicatifs (profiles: [application])

| Service | Image par défaut | Port interne / exposé | Dépendances (service_healthy) | Rôle et variables clés |
| :--- | :--- | :--- | :--- | :--- |
| gateway | dwms/gateway:local | 8080 (${GATEWAY_PORT:-8080}:8080) | locations, map, requests, realtime | Point d'entrée API, JWT (JWT_SECRET, JWT_ALGORITHM, TTL), CORS_ALLOWED_ORIGINS, RATE_LIMIT_PER_MINUTE, routage vers les microservices (8001–8004) et contrôle /healthz via node. |
| locations | dwms/locations:local | 8001 | locations-db, mosquitto | Ingestion/gestion des localisations (postgresql+asyncpg sur locations-db, schéma locations), abonnement MQTT (MQTT_HOST, MQTT_PORT, MQTT_TOPIC_BINS, MQTT_CLIENT_ID) et contrôle /healthz. |
| map | dwms/map:local | 8002 | redis | Génération/mise en cache cartographique (REDIS_URL, MAP_CACHE_TTL_SECONDS, PALETTE_CONFIG_PATH, MAP_TILE_SOURCE_URL, centrage/zoom, MAP_MAX_FEATURES_PER_QUERY) et contrôle /healthz. |
| requests | dwms/requests:local | 8003 | requests-db | Gestion des demandes (postgresql+asyncpg sur requests-db, schéma requests), paramètres SPF_* (SPF_CONTACT_EMAIL, SPF_WEBHOOK_URL, SPF_DEFAULT_SLA_HOURS) et contrôle /healthz. |
| realtime | dwms/realtime:local | 8004 (${REALTIME_PORT:-8081}:8004) | redis | Diffusion temps réel connectée à Redis (REDIS_URL / REDIS_HOST / REDIS_PORT / REDIS_DB) et contrôle /healthz via node. |
| notifications | dwms/notifications:local | — | redis | Envoi de notifications (EMAIL_PROVIDER, paramètres SMTP_*, SMS_PROVIDER, SMS_API_KEY) et file/état via REDIS_URL. |
| analytics | dwms/analytics:local | 8006 | analytics-db | Traitement analytique (postgresql+asyncpg sur analytics-db, schéma analytics) et contrôle /healthz via Python (urllib.request). |

## 3. Infrastructure, persistance et réseau
- *Bases géospatiales (postgis/postgis:16-3.4)* : locations-db, requests-db et analytics-db initialisent POSTGRES_DB, POSTGRES_USER et POSTGRES_PASSWORD, montent leur volume dédié sur /var/lib/postgresql/data et vérifient leur disponibilité via pg_isready.
- *Cache (redis:7.4-alpine)* : redis démarre avec redis-server --appendonly yes, persiste les données sur /data (redis-data) et répond à redis-cli ping.
- *Courtier MQTT (eclipse-mosquitto:2.0.20)* : mosquitto persiste /mosquitto/data (mosquitto-data) et /mosquitto/log (mosquitto-log), avec un healthcheck sur le port 1883 ($SYS/broker/uptime).
- *Volumes et réseau* : volumes nommés locations-db-data, requests-db-data, analytics-db-data, redis-data, mosquitto-data, mosquitto-log rattachés au réseau bridge dwms, avec restart: unless-stopped sur les services.

## 4. Points d'attention et bonnes pratiques
- *Activation du profil* : utiliser docker compose --profile application up -d pour démarrer les services applicatifs en plus de l'infrastructure.
- *Secrets et variables* : remplacer les valeurs par défaut (change-me-...) via des variables d'environnement ou un fichier .env local non commité.
- *Cohérence du fichier* : vérifier dans le fichier complet qu'aucune clé d'environnement n'est dupliquée (par exemple MQTT_HOST ou REDIS_URL dans les diffs) afin qu'une ligne n'écrase pas l'autre.
