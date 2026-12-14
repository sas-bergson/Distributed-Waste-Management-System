# Kubernetes manifests (Feature 3)

**Service:** `infrastructure/k8s` · **Owner (IMP):** EBODE ADA ERIKA, `ebodeadaerika` · **Status:** draft

## Purpose

These manifests describe all DWMS services and their supporting infrastructure (PostGIS, Redis, Mosquitto) in one Kubernetes namespace, `dwms`. They are applied with a single Kustomize command, so a developer or operator can bring up the whole platform on a local or shared cluster. The service images are `nginx:alpine` placeholders until the real images exist.

## Where it fits

```mermaid
flowchart TB
  user([Client / port-forward]) --> gwsvc
  subgraph ns[Namespace: dwms]
    subgraph stateless[Stateless services - Deployments, 2 replicas each]
      gwsvc[Service gateway] --> gw[Deployment gateway]
      locsvc[Service locations] --> loc[Deployment locations]
      mapsvc[Service map] --> map[Deployment map]
      reqsvc[Service requests] --> req[Deployment requests]
      rtsvc["Service realtime<br/>sessionAffinity: ClientIP"] --> rt[Deployment realtime]
      notif["Deployment notifications<br/>worker, no Service"]
    end
    subgraph infra[Infrastructure - 1 replica each]
      redissvc[Service redis] --> redis[Deployment redis]
      mqsvc[Service mosquitto] --> mq[Deployment mosquitto]
      mqcfg[(ConfigMap mosquitto-config)] -.-> mq
      pgsvc["Headless Service postgis<br/>clusterIP: None"] --> pg[StatefulSet postgis]
      pg --> pvc[(PVC data 1Gi)]
      secret[(Secret postgis-credentials<br/>created outside Git)] -.-> pg
    end
  end
```

The diagram shows the Kubernetes resources the manifests create. Only the `gateway` Service is meant as the entry point; every Service is reachable inside the cluster only (type `ClusterIP`).

| Component | Kind | Replicas | Service |
| --- | --- | --- | --- |
| postgis | StatefulSet, 1Gi PVC | 1 | Headless (`clusterIP: None`) |
| redis | Deployment | 1 | ClusterIP |
| mosquitto | Deployment, ConfigMap | 1 | ClusterIP |
| gateway | Deployment | 2 | ClusterIP |
| locations | Deployment | 2 | ClusterIP |
| map | Deployment | 2 | ClusterIP |
| requests | Deployment | 2 | ClusterIP |
| realtime | Deployment | 2 | ClusterIP, `sessionAffinity: ClientIP` |
| notifications | Deployment | 2 | None (queue worker, receives no traffic) |

Files in `infrastructure/k8s/`:

| File | Contents |
| --- | --- |
| `namespace.yaml` | The `dwms` namespace |
| `kustomization.yaml` | Entry point: namespace, resource list, common labels |
| `postgis.yaml` | Headless Service and StatefulSet with a persistent volume |
| `redis.yaml` | Deployment and Service |
| `mosquitto.yaml` | ConfigMap, Deployment and Service for the MQTT broker |
| `gateway.yaml`, `locations.yaml`, `map.yaml`, `requests.yaml`, `realtime.yaml` | One Deployment and one Service each |
| `notifications.yaml` | Deployment only |

## API

N/A. The manifests define no API of their own. Each service listens on port 80 behind its Service. The real endpoints are documented with each service's own OpenAPI file in `docs/api/`.

## Data model

N/A for tables and events: this feature owns none. It provisions storage only: the `postgis` StatefulSet claims a 1Gi `ReadWriteOnce` volume mounted at `/var/lib/postgresql/data`, with `PGDATA` set to the `pgdata` subfolder. Schemas belong to the features that use the database.

## Configuration

The PostGIS container reads its settings from the Secret `postgis-credentials`, which is not stored in Git:

| Variable | Required | Default | Meaning |
| --- | --- | --- | --- |
| `POSTGRES_USER` | yes | none | Database user, from the Secret |
| `POSTGRES_PASSWORD` | yes | none | Password for that user, from the Secret |
| `POSTGRES_DB` | yes | none | Database created on first start, from the Secret |
| `PGDATA` | no | `/var/lib/postgresql/data/pgdata` | Data directory, set in `postgis.yaml` |

Resources per container:

| Component | CPU request / limit | Memory request / limit |
| --- | --- | --- |
| postgis | 100m / 1 | 256Mi / 512Mi |
| redis | 50m / 250m | 64Mi / 128Mi |
| mosquitto | 25m / 250m | 32Mi / 64Mi |
| gateway, locations, map, requests, realtime, notifications | 25m / 100m | 32Mi / 64Mi |

Health probes:

| Component | Probe type | Target |
| --- | --- | --- |
| postgis | exec (startup, readiness, liveness) | `pg_isready` |
| redis | exec | `redis-cli ping` |
| mosquitto | TCP | port 1883 |
| gateway, locations, map, requests, realtime, notifications | HTTP | `/` on port 80 |

Probe timeouts are 3 seconds, because the Kubernetes default of 1 second was too strict on a slow machine. PostGIS has a startup probe that allows up to 5 minutes (60 checks, 5 seconds apart) for first-time initialisation before the liveness probe can restart the container.

```mermaid
sequenceDiagram
  participant K as kubelet
  participant P as postgis container
  K->>P: start container
  loop every 5s, up to 60 times (5 min)
    K->>P: startupProbe: pg_isready
  end
  Note over K,P: readiness and liveness wait until startup passes
  loop every 5s
    K->>P: readinessProbe: pg_isready
  end
  loop every 10s
    K->>P: livenessProbe: pg_isready
  end
  Note over K,P: liveness failure restarts the container
```

## Errors

Manifests produce no HTTP errors. Failures show up as pod states:

| Pod state | When | First check |
| --- | --- | --- |
| `CreateContainerConfigError` on `postgis-0` | The Secret `postgis-credentials` does not exist | Create the Secret (see Run and test locally) |
| `Pending` or `ContainerCreating` on `postgis-0` | The node is short of memory, or the volume is still provisioning | `kubectl -n dwms describe pod postgis-0` |
| Restarts on `postgis-0` | A probe failed repeatedly | `kubectl -n dwms logs postgis-0 --previous` |
| `CrashLoopBackOff` on `mosquitto` | Broker fails to start | `kubectl -n dwms logs deployment/mosquitto --previous --tail=30` |
| `no matching resources found` right after apply | Pods are not created yet | Wait a few seconds and retry the `kubectl wait` command |

## Run and test locally

**Purpose:** bring up the whole stack on a local cluster such as kind, and confirm that every pod is Ready.

**Before you start:** `kubectl` installed, and a running cluster (for example a kind cluster).

```bash
# 1. Check that the manifests render (no cluster changes)
kubectl kustomize infrastructure/k8s > /dev/null

# 2. Create the namespace and the database Secret (use your own password; never commit it)
kubectl apply -f infrastructure/k8s/namespace.yaml
kubectl -n dwms create secret generic postgis-credentials \
  --from-literal=POSTGRES_USER=dwms \
  --from-literal=POSTGRES_PASSWORD='<choose-a-password>' \
  --from-literal=POSTGRES_DB=dwms

# 3. Deploy
kubectl apply -k infrastructure/k8s
```

**Verify:**

```bash
kubectl -n dwms get pods
kubectl -n dwms port-forward svc/gateway 8080:80
curl http://127.0.0.1:8080/
```

All pods should reach `Running` with every container Ready. PostGIS can take a few minutes the first time. Because the services are nginx placeholders, the gateway answers with the default nginx page.

**Clean up:** deleting the namespace removes everything, including the Secret and the PostGIS volume.

```bash
kubectl delete namespace dwms
```

## Limits and known gaps

- The service images and the HTTP probe paths are placeholders. Each service file has a TODO to switch the probes to `/healthz` once the real image exposes it. For `notifications`, an exec probe or a health endpoint should replace the HTTP probe once the real worker exists.
- The Mosquitto broker allows anonymous connections. This is acceptable for local development and is flagged for Feature 22.
- The Secret is created by hand at deploy time. Proper secrets management belongs to Feature 6.
- Mosquitto crashed in an earlier local run and the cause was not confirmed. Check the logs with the command in the Errors table.
- The manifests have not yet been confirmed on a clean cluster run in this page; see the pull request for the latest test evidence.

## Related

- Pull request: [#136](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/136)
- The ADR and the guide for Feature 3 belong to the DOC role of this feature (`docs/chore/k8s-adr`).
- Landing page: [Kubernetes (Feature 3)](../index.md)
