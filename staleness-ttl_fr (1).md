# Feature 6 : Staleness & TTL (fraîcheur et validité des rapports)

**Module :** `locations` — Sous-équipe 6 (`Staleness TTL`)  
**Statut :** Proposé (mis à jour avec les critères de test)  
**Références :** Discussion `#295` (`ADR 0005` / `ADR 0006`), réservation `23/IMP` (`#257`)

> **Note :** La Discussion `#295` soulève un **TTL de rapport de 5 jours** et une **règle de bac hors ligne de 30 minutes** comme questions ouvertes (`@chillanicole-cell`). Les deux valeurs sont documentées ici comme paramètres proposés, en attente de confirmation finale.

---

## 1. Vue d'ensemble et objectifs

Ce document décrit les règles de temps qui gouvernent la **fraîcheur des données (staleness)** et la **durée de validité d'un rapport (TTL — Time To Live, durée de vie)** dans le service `locations`. Il définit précisément :

- Combien de temps un rapport de déchets reste **valide et actif** ;
- Comment la **péremption à la lecture** (*staleness on read*) est évaluée dynamiquement à partir de `observed_at` ;
- Comment distinguer un **rapport expiré ou périmé** d'un **bac hors ligne** ;
- Comment ces règles s'appliquent aux **rapports d'utilisateurs** et à la **télémétrie IoT des bacs** ;
- Comment les testeurs (QA) peuvent **vérifier l'expiration du TTL et la péremption** de façon déterministe.

### Concepts clés distingués

| Concept | Question à laquelle il répond | Mécanisme |
| :--- | :--- | :--- |
| **Acceptation à l'ingestion** | Le message reçu est-il valide et sans doublon à son arrivée ? | `Idempotency-Key` / `<bin_id>:<measured_at>` |
| **Fraîcheur de l'observation** | Le rapport reflète-t-il encore l'état réel actuel ? | **Péremption à la lecture** via `observed_at` |
| **Durée de vie du rapport (TTL)** | Combien de temps le rapport reste-t-il actif avant d'expirer ? | **TTL** ancré côté serveur (proposé : **5 jours**) |

---

## 2. Périmètre

### Inclus
- Évaluation de la **péremption à la lecture** à partir de `observed_at` (`claim: 23/IMP #257`).
- Fenêtre de validité d'un rapport / cycle de vie du **TTL** (proposé : 5 jours).
- Coordination entre les mises à jour du registre `locations.bins` (`last_seen_at`, dernier `fill_pct`) et les mises à jour des rapports ouverts (déclenchées seulement lors d'un **changement de catégorie** de remplissage, *bucket*).
- Séparation entre le **TTL d'un rapport (5 jours)** et le **seuil de bac hors ligne (30 minutes)**.
- Scénarios de test et méthodes de vérification pour l'application du TTL et de la péremption.

### Exclus
- Les détails de bas niveau du broker MQTT et du pont d'ingestion (`Feature 5 — MQTT Ingestion`).
- La logique complète de routage par proximité (requêtes KNN de l'`ADR 0006` et seuils d'hystérésis `> 90 %` / `< 70 %`), sauf l'exclusion des bacs périmés ou hors ligne.
- Le circuit d'envoi et de stockage des photos (`F19` / `photo-svc`).

---

## 3. Définitions temporelles

| Champ / Terme | Définition |
| :--- | :--- |
| `measured_at` | Horodatage auquel le capteur du bac a enregistré la mesure. |
| `observed_at` | Horodatage d'observation de référence, utilisé pour calculer la **péremption à la lecture**. |
| `received_at` | Horodatage côté serveur auquel l'API a reçu le message (indépendant du décalage d'horloge du client). |
| `created_at` | Horodatage côté serveur auquel l'enregistrement du rapport a été créé dans `locations`. |
| **Péremption à la lecture** | Vérification faite au moment de la lecture, qui compare `now()` à `observed_at` pour signaler les observations anciennes sans supprimer l'enregistrement. |
| **TTL du rapport** | Durée maximale pendant laquelle un rapport est actif avant de passer à l'état `expired` (proposé : **5 jours**). |
| **Bac hors ligne** | Un bac dont le `last_seen_at` dans `locations.bins` dépasse le seuil d'inactivité (proposé : **30 minutes**). |

---

## 4. Flux de traitement et cycle de vie

```text
Télémétrie IoT :
  bacs ──► télémétrie MQTT ──► mqtt-bridge ──► API de rapports IoT
                                                   │
                                                   ├──► Mise à jour de locations.bins (last_seen_at, fill_pct)
                                                   └──► Catégorie changée ? ──► Mise à jour/Création d'un rapport ouvert (observed_at + TTL)

Rapport d'utilisateur :
  personnes ──► Gateway ──► API de rapports utilisateurs ──► Création du rapport (created_at, observed_at + TTL)

Chemin de lecture (GET) :
  Client ──► API Locations ──► Vérification du TTL (expiré ?) + Évaluation de la péremption à la lecture (observed_at) ──► Réponse
```

---

# Feature 6 : Staleness & TTL (rapport de localisation)

## 1. Vue d'ensemble et objectif

Dans un système distribué de gestion des déchets, les camions de collecte, les bacs et les agents de terrain envoient en continu des mises à jour de position et d'état sur des réseaux mobiles peu fiables. Sans garantie explicite de fraîcheur, les moteurs de routage, les répartiteurs et les tableaux de bord de supervision risquent d'agir sur des coordonnées périmées ou sur une télémétrie de bac périmée.

Ce document décrit le mécanisme de **Staleness & Time-To-Live (TTL)** du sous-système de rapport de localisation. Il définit comment les enregistrements de position sont horodatés, évalués pour leur fraîcheur, basculés dans l'état `STALE`, puis expirés ou supprimés sur les nœuds et caches distribués.

### Objectifs
- **Garantie de fraîcheur des données :** permettre aux consommateurs de distinguer les positions actives en temps réel des nœuds en retard ou déconnectés.
- **Incertitude bornée :** imposer des fenêtres de TTL déterministes par classe d'entité (véhicules, bacs intelligents, personnel de terrain).
- **Dégradation progressive :** conserver les dernières coordonnées connues pour la visibilité opérationnelle et l'audit, sans polluer les calculs de répartition actifs.
- **Tolérance au partitionnement :** gérer sans risque le décalage d'horloge et les livraisons réseau retardées dans des environnements distribués.

---

## 2. Périmètre et définitions

| Terme | Définition |
| :--- | :--- |
| **Horodatage de l'événement (`reported_at`)** | Horodatage UTC généré par l'appareil émetteur au moment où la mesure GPS/capteur a été capturée. |
| **Horodatage d'ingestion (`ingested_at`)** | Horodatage UTC enregistré par le serveur lorsqu'il reçoit et valide le message de position. |
| **TTL (`ttl_seconds`)** | Durée maximale (en secondes) pendant laquelle un rapport de position reste `FRESH` avant de devenir `STALE`. |
| **Expiration définitive (`retention_ttl`)** | Durée maximale avant qu'un enregistrement périmé soit retiré du stockage chaud/cache et archivé. |
| **Âge de péremption (`age`)** | Temps écoulé depuis l'horodatage de référence : $\text{age} = t_{\text{now}} - t_{\text{ref}}$. |

---

## 3. Architecture et cycle de vie

Chaque rapport de position passe par trois états déterministes, gérés par le service de localisation et une tâche périodique de nettoyage (en plus de l'évaluation à la lecture) :

1. **`FRESH` :** $0 \le \text{age} \le \text{ttl\_seconds}$. Valide pour l'optimisation de tournées, la répartition du camion le plus proche et les marqueurs de carte en direct.
2. **`STALE` :** $\text{ttl\_seconds} < \text{age} \le \text{retention\_ttl}$. Exclu de la répartition automatique ; signalé par un avertissement dans l'interface et les API, tout en conservant la dernière position connue.
3. **`EXPIRED` :** $\text{age} > \text{retention\_ttl}$. Retiré du cache actif et du stockage chaud ; la trajectoire historique reste dans le stockage froid si l'audit est activé.

### Diagramme des transitions d'état

```mermaid
stateDiagram-v2
    [*] --> FRESH : Mise à jour reçue\n(age = 0, minuterie remise à zéro)
    FRESH --> FRESH : Heartbeat / nouveau rapport reçu\n(avant la fin du TTL)
    FRESH --> STALE : age > ttl_seconds\n(vérification à la lecture ou nettoyeur de TTL)
    STALE --> FRESH : Nouveau rapport de position valide reçu
    STALE --> EXPIRED : age > retention_ttl\n(politique de suppression déclenchée)
    EXPIRED --> [*] : Retiré du stockage d'état chaud
```

<!-- Les sections 4 à 7 n'ont pas été fournies. -->

---

## 8. Stratégie de tests et de vérification

Pour valider que la fraîcheur des positions, l'expiration du TTL et le filtrage des données périmées se comportent de façon fiable sur des nœuds distribués, la matrice de tests et les outils de vérification suivants sont définis.

### Outils de test recommandés
- **Tests unitaires et d'intégration :** `pytest` (Python) ou `Jest` / `Supertest` (Node.js), avec une horloge simulée déterministe (`freezegun` ou `jest.useFakeTimers()`) pour simuler l'expiration du TTL sans attendre en temps réel.
- **Vérification de l'API et des contrats :** `Postman` / `Newman` ou des scripts `curl` pour contrôler les transitions de `freshness.status` et le filtre `include_stale`.
- **Cache distribué et tests de charge :** `Redis CLI` (pour inspecter le `TTL` et la suppression des clés) et `k6` ou `Locust` pour simuler des heartbeats de camions concurrents et des retards réseau.

### Matrice des cas de test

| ID du test | Scénario | Entrée / Préparation | Résultat attendu |
| :--- | :--- | :--- | :--- |
| **TC-01** | **Ingestion d'une position fraîche** | `POST /locations` pour un camion actif (`ttl_seconds = 30`), lecture immédiate (`age = 2s`). | HTTP `200 OK` ; `freshness.status` vaut `"FRESH"` ; l'entité apparaît dans `/locations/active`. |
| **TC-02** | **Détection de péremption à la lecture** | Avancer l'horloge simulée de `35s` (`age > 30s`) avant le passage du nettoyeur ; appeler `GET /locations/{id}`. | La réponse renvoie immédiatement `freshness.status: "STALE"` et exclut le camion de la répartition active. |
| **TC-03** | **Récupération à la reconnexion** | Envoyer un nouveau heartbeat valide avec un `reported_at` UTC actuel pour une entité `STALE`. | L'état repasse à `"FRESH"` ; `expires_at` est remis à `reported_at + ttl_seconds`. |
| **TC-04** | **Rejet d'un paquet hors d'ordre** | Envoyer un paquet retardé dont le `reported_at` est plus ancien que celui actuellement stocké. | L'état en direct et le TTL actif ne sont pas écrasés ; le paquet va seulement dans les journaux historiques. |
| **TC-05** | **Correction du décalage d'horloge** | Envoyer un message dont le `reported_at` est `4s` en avance sur l'heure du serveur (dans la tolérance de `+5s`). | Le serveur ramène `reported_at` à `ingested_at` pour que l'enregistrement ne reste pas artificiellement `FRESH`. |
| **TC-06** | **Expiration définitive et suppression** | Avancer l'horloge au-delà de `retention_ttl` (`> 24h`) et déclencher le nettoyeur de TTL. | L'enregistrement passe à `EXPIRED`, est retiré du cache chaud/de la base, et n'apparaît plus dans les endpoints en direct. |

### Exemples de commandes de vérification (`curl`)

```bash
# 1. Envoyer une nouvelle position de camion
curl -X POST http://localhost:8080/api/v1/locations \
  -H "Content-Type: application/json" \
  -d '{"entity_id": "truck-cm-042", "entity_type": "COLLECTION_TRUCK", "latitude": 3.8480, "longitude": 11.5021, "reported_at": "2026-12-14T10:00:00Z"}'

# 2. Lire les positions actives pour la répartition (exclut les entités STALE par défaut)
curl -X GET "http://localhost:8080/api/v1/locations/active?include_stale=false"

# 3. Lire la vue superviseur (inclut les entités FRESH et STALE)
curl -X GET "http://localhost:8080/api/v1/locations/active?include_stale=true"
```
