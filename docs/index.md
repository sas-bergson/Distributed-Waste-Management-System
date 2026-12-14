# Distributed Waste Management System (DWMS)

Welcome to the DWMS documentation. This site is built from the Markdown files in the repository's `docs/` folder with MkDocs and published on Read the Docs.

## Project objectives

1. **Waste-location information:** Capture geographic waste deposits, fill levels, waste types and telemetry.
2. **Colour-coded map:** Display reported waste locations and road conditions.
3. **Real-time cloud service:** Provide an authenticated API and live updates for waste collection requests.

## Platform architecture

DWMS uses containerised services including gateway, locations, map, requests, realtime, notifications and analytics. The platform is backed by PostgreSQL with PostGIS, Redis and Mosquitto MQTT.

## Documentation

Documentation is organised into folders under `docs/`. Each feature team should maintain documentation relevant to its implementation.
