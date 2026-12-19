# DWMS — Fonctionnalité 20 : Idempotence

## Guide préliminaire de conception et de documentation

| Élément | Détails |
|---|---|
| Projet | Distributed Waste Management System (DWMS) |
| Groupe | Groupe 4 — Locations |
| Objectif | Objectif 1 — Signalement des emplacements de déchets |
| Fonctionnalité | 20 — Idempotence |
| Auteur | Benenwei Candy-Bright |
| Matricule | ICTU20234458 |
| GitHub | @candyB77 |
| Rôle | Documentation (DOC — 2e rédactrice) |
| Branche DOC prévue | `docs/obj1/idempotency-adr` |
| Branche d'implémentation | `feat/obj1/idempotency` |
| Branche de test | `test/obj1/idemptency` |
| Livrable DOC attendu | Guide d'architecture et d'implémentation de l'idempotence |
| Statut du document | Brouillon préliminaire — soumis à l'examen de l'équipe |
| Version | 0.1 |
| Date | 14 décembre 2026 |

**Note importante sur le statut :** Ce document constitue une proposition préliminaire de conception et de documentation destinée à faciliter la coordination entre les membres IMP, TEST et DOC. Les chemins exacts des points de terminaison, le nom de l'en-tête, la portée des clés, le mécanisme de stockage, la durée de conservation, les règles de renvoi des réponses et le comportement en cas d'erreur doivent être confirmés à partir du dépôt, du contrat API de l'équipe d'implémentation et des exigences de l'enseignant avant que ce document puisse être considéré comme définitif.

## 1. Introduction

Le Distributed Waste Management System (DWMS) est une plateforme distribuée conçue pour collecter, gérer et visualiser les informations relatives aux emplacements des déchets. La fonctionnalité 20 — Idempotence appartient au Groupe 4 — Locations et contribue à l'Objectif 1 : Signalement des emplacements de déchets.

L'idempotence est une propriété de fiabilité qui permet à un client de répéter une requête en toute sécurité sans que la même opération souhaitée soit exécutée plusieurs fois. Elle est particulièrement importante dans les systèmes distribués, car les interruptions réseau, les délais d'attente et les réponses perdues peuvent empêcher un client de savoir si une requête a été traitée avec succès.

Ce document décrit le comportement d'idempotence proposé, le cycle de vie des requêtes, les attentes relatives à l'API, les considérations liées au stockage, les contrôles de sécurité, les scénarios de test, les dépendances, les responsabilités de l'équipe et les décisions qui restent à confirmer.

## 2. Contexte du projet et problématique

Un citoyen ou un agent de terrain peut soumettre un signalement de déchets à partir d'une application mobile. Le client envoie la requête à l'API, mais le réseau peut échouer avant que la réponse n'atteigne l'appareil. Le serveur peut déjà avoir créé le signalement même si le client n'a reçu aucune confirmation. Si le client réessaie sans mécanisme de protection, le système risque de créer un deuxième signalement pour la même action.

Des situations similaires peuvent se produire lorsqu'une passerelle répète une requête vers un service amont, lorsqu'un appareil se reconnecte après avoir été hors ligne ou lorsqu'une application cliente renvoie automatiquement une requête dont le délai d'attente a expiré.

L'idempotence fournit un mécanisme contrôlé permettant de reconnaître une nouvelle tentative correspondant à la même opération logique et de renvoyer un résultat cohérent au lieu de répéter l'opération. Cela ne signifie pas que deux requêtes ayant un corps identique sont nécessairement des doublons : le système doit disposer d'une clé et d'une portée convenues pour identifier une même opération.

## 3. Objectifs

- Empêcher la création de ressources en double lorsqu'un client répète la même requête logique.
- Fournir une réponse cohérente aux requêtes répétées utilisant une même clé d'idempotence valide.
- Améliorer la fiabilité lorsque les clients subissent des délais d'attente, des pertes de connexion ou des résultats incertains.
- Protéger la cohérence des données entre les opérations API et les opérations de persistance.
- Définir la manière dont les clés sont générées, délimitées, stockées, validées et expirées.
- Définir un comportement clair pour les requêtes simultanées utilisant la même clé.
- Rendre le comportement d'idempotence observable et testable.
- Documenter le contrat afin que l'implémentation, les tests et l'intégration cliente suivent les mêmes règles.

## 4. Portée

### 4.1 Éléments inclus

- Prise en charge de l'idempotence pour certaines opérations API qui modifient l'état, en particulier la création d'un signalement de déchets lorsque cela est approuvé.
- Réception et validation d'une clé d'idempotence fournie par le client.
- Association d'une clé à l'utilisateur ou au locataire authentifié ainsi qu'à l'opération concernée.
- Détection d'une requête répétée utilisant la même clé.
- Renvoi du résultat initial d'une requête doublon déjà terminée, conformément au contrat convenu.
- Détection de la réutilisation d'une même clé avec un contenu de requête différent.
- Gestion des requêtes simultanées utilisant la même clé.
- Stockage du résultat de l'opération et de son état de traitement.
- Définition de l'expiration des clés et de leur durée de conservation.
- Documentation des exigences de sécurité, de gestion des erreurs, de journalisation et de test.

### 4.2 Éléments exclus ou dépendants d'autres fonctionnalités

- Définition du modèle complet de la ressource API Waste Report (Fonctionnalité 18).
- Téléversement des photos et stockage des pièces jointes (Fonctionnalité 19).
- Implémentation de la connexion et du renouvellement JWT (Fonctionnalité 12).
- Schéma définitif de la base de données et persistance géographique (Fonctionnalité 21), sauf lorsqu'un enregistrement d'idempotence doit être persisté.
- Ingestion MQTT et déduplication spécifique à la télémétrie, sauf inclusion explicite dans la portée approuvée de la Fonctionnalité 20.
- Plateforme générale de transactions distribuées.
- Garantie d'une livraison exactement une fois pour tous les services externes ou courtiers de messages.
- Modification de la signification métier d'un signalement de déchets ou décision visant à déterminer si deux signalements similaires décrivent le même incident réel.

Les limites ci-dessus doivent être harmonisées avec le catalogue des fonctionnalités le plus récent et avec la portée convenue par l'équipe d'implémentation.

## 5. Acteurs et responsabilités

| Acteur | Description | Interaction attendue |
|---|---|---|
| Citoyen / Agent de terrain | Personne qui soumet un signalement de déchets | Envoie une requête avec une clé d'idempotence et peut la répéter en toute sécurité si nécessaire |
| Application cliente | Application Web ou mobile | Génère et conserve une clé pour une opération logique |
| API Gateway | Point d'entrée des requêtes API | Achemine les requêtes et applique les contrôles de passerelle sans modifier la signification de la clé |
| Service Locations / Report | Service responsable des signalements de déchets | Valide la requête et applique le processus d'idempotence |
| Stockage d'idempotence | Persistance des clés et de l'état des opérations | Stocke la portée de la clé, l'empreinte de la requête, le statut et le résultat pouvant être renvoyé |
| Service d'authentification | Fournit l'identité de l'appelant | Fournit une identité fiable utilisée pour définir la portée d'une clé |
| Membre IMP | Implémente la fonctionnalité | Confirme le contrat API et le comportement de l'implémentation |
| Membre TEST | Vérifie le comportement attendu | Teste la première requête, les nouvelles tentatives, les conflits, la concurrence et l'expiration |
| Membre DOC | Documente la fonctionnalité | Maintient le guide d'idempotence et consigne les décisions non résolues |

## 6. Architecture générale proposée

### 6.1 Flux de traitement d'une requête

Application cliente  
↓  
Requête HTTPS + `Idempotency-Key`  
↓  
API Gateway  
↓  
Requête authentifiée  
↓  
Service Locations / Report  
↓  
Validation de la clé et calcul de l'empreinte de la requête  
↓  
Gestionnaire d'idempotence  
↓  
Vérification ou réservation atomique de la clé  
↓  
Stockage d'idempotence  
↓  
Nouvelle clé / clé déjà traitée / clé en cours de traitement  
↓  
Opération métier  
↓  
Création du signalement de déchets une seule fois  
↓  
Persistance du signalement  
↓  
Enregistrement du résultat final pour un éventuel renvoi  
↓  
Renvoi de la réponse au client

Ce diagramme représente un flux logique proposé. L'équipe d'implémentation doit confirmer si le gestionnaire d'idempotence fait partie du service Locations, s'il s'agit d'un composant middleware partagé ou d'un service distinct. La conception finale doit éviter les dépendances inutiles entre services.

### 6.2 Flux de la première requête

1. Le client crée une clé unique pour une opération logique.
2. Le client envoie la requête avec la clé et les informations d'authentification requises.
3. Le serveur authentifie l'appelant et valide la requête.
4. Le serveur calcule une empreinte stable du contenu pertinent de la requête.
5. Le serveur vérifie de manière atomique si la clé existe déjà dans la portée convenue.
6. Si la clé est nouvelle, le serveur la réserve et traite l'opération métier.
7. Le serveur enregistre le résultat final associé à la clé.
8. Le serveur renvoie le résultat au client.

### 6.3 Flux d'une nouvelle tentative

1. Le client ne reçoit pas de réponse ou ne sait pas avec certitude si l'opération a réussi.
2. Le client répète la même opération logique en utilisant la même clé d'idempotence.
3. Le serveur retrouve la clé existante dans la même portée.
4. Le serveur compare l'empreinte de la requête entrante à celle qui est stockée.
5. Si les requêtes correspondent et que le traitement est terminé, le serveur renvoie le résultat stocké conformément au contrat API.
6. L'opération métier n'est pas exécutée une deuxième fois.

## 7. Exigences fonctionnelles

| ID | Exigence |
|---|---|
| FR-01 | L'API doit accepter une clé d'idempotence pour les opérations identifiées comme nécessitant une protection contre les nouvelles tentatives. |
| FR-02 | Le serveur doit valider la présence et le format de la clé conformément au contrat approuvé. |
| FR-03 | Le serveur doit définir la portée des clés à l'aide de l'identité fiable de l'appelant ou du locataire et de l'opération concernée. |
| FR-04 | Le serveur doit associer toute nouvelle clé à une empreinte de requête. |
| FR-05 | Le serveur doit empêcher qu'une même clé associée à une même requête logique exécute l'opération métier plusieurs fois pendant la période de conservation. |
| FR-06 | Le serveur doit renvoyer un résultat cohérent pour une requête doublon terminée, comme défini dans le contrat. |
| FR-07 | Le serveur doit détecter la réutilisation d'une clé avec une empreinte de requête différente. |
| FR-08 | Le serveur doit définir et gérer les requêtes qui arrivent simultanément avec la même clé. |
| FR-09 | Le système doit définir la représentation et les règles de nouvelle tentative des opérations incomplètes ou échouées. |
| FR-10 | Le système doit définir l'expiration des clés et leur nettoyage. |
| FR-11 | Le système doit éviter d'exposer des données sensibles de requête ou de réponse dans les enregistrements d'idempotence et les journaux. |
| FR-12 | Des tests automatisés doivent vérifier les scénarios de réussite, de nouvelle tentative, de conflit, de concurrence, d'expiration et d'échec. |

## 8. Exigences relatives aux données

Les champs suivants constituent une première proposition pour un enregistrement d'idempotence. Le membre IMP doit confirmer les noms exacts des champs, leurs types, les index, leur caractère obligatoire et la technologie de stockage.

| Champ | Type proposé | Objectif | Obligatoire ? |
|---|---|---|---|
| `id` | UUID | Identifiant unique de l'enregistrement d'idempotence | Oui |
| `key` | String | Clé d'idempotence fournie par le client | Oui |
| `scope` | String / clé composite | Identifie l'appelant ou le locataire et l'opération | Oui |
| `request_fingerprint` | String / hash | Représente le contenu pertinent de la requête | Oui |
| `status` | Enum | État du traitement, par exemple `IN_PROGRESS` ou `COMPLETED` | Oui |
| `response_status` | Integer | Code HTTP de l'opération terminée | Une fois terminée |
| `response_body` | JSON / référence | Réponse pouvant être renvoyée ou référence sécurisée vers celle-ci | À confirmer |
| `resource_id` | UUID / string | Identifiant de la ressource créée ou affectée | Si applicable |
| `created_at` | Timestamp | Date et heure de la première acceptation de la clé | Oui |
| `updated_at` | Timestamp | Date et heure de la dernière mise à jour de l'enregistrement | Oui |
| `expires_at` | Timestamp | Date et heure après lesquelles la clé peut être supprimée ou réutilisée | À confirmer |

**Note sur la modélisation des données :** La clé ne doit pas être considérée comme globalement unique, sauf si l'équipe choisit explicitement cette politique. Une contrainte d'unicité limitée à une portée donnée est généralement nécessaire afin que des utilisateurs ou locataires différents n'interfèrent pas les uns avec les autres. La portée exacte doit être convenue et appliquée de manière cohérente.

## 9. Contrat API proposé

Les exemples suivants sont des propositions destinées à la discussion. Ils doivent être vérifiés par rapport à la spécification OpenAPI faisant autorité et à l'implémentation réelle. La Fonctionnalité 18 identifie la création d'un signalement de déchets comme une opération POST ; la Fonctionnalité 20 peut ajouter un comportement d'idempotence à cette opération.

**Exemple d'en-têtes de requête :**

```http
POST /v1/api/locations HTTP/2
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access_token>
Idempotency-Key: 01JEV8M9Q3EXAMPLE
```

**Exemple de corps de requête :**

```json
{
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "quantity": 3,
  "quantity_unit": "BAGS",
  "observed_at": "2026-12-14T08:30:00Z",
  "source_type": "CITIZEN",
  "description": "Plusieurs sacs de déchets ménagers sont visibles au bord de la route."
}
```

### 9.1 Première requête réussie

Si la clé est nouvelle et que la requête est valide, le service traite l'opération et renvoie la réponse de succès normale définie par l'API Waste Report.

```http
HTTP/2 201 Created
Content-Type: application/json
Location: /v1/api/locations/{report_id}
```

```json
{
  "id": "{report_id}",
  "latitude": 3.8667,
  "longitude": 11.5167,
  "waste_type": "HOUSEHOLD",
  "status": "PENDING_VERIFICATION"
}
```

Le corps de réponse est fourni à titre d'illustration. Le schéma officiel du signalement et les valeurs de statut relèvent de la Fonctionnalité 18.

### 9.2 Requête répétée avec la même clé et le même contenu

Si le même appelant authentifié répète la même requête logique avec la même clé alors que le résultat stocké est toujours valide, le service ne doit pas créer un autre signalement. Il doit renvoyer le résultat initial conformément à la politique de renvoi convenue.

Le code de statut exact, les en-têtes de renvoi et la question de savoir si le corps de réponse doit être strictement identique octet par octet doivent être confirmés par le membre IMP et consignés dans le contrat OpenAPI.

### 9.3 Même clé avec un contenu différent

Si un appelant réutilise une clé tout en modifiant le contenu de la requête, le service doit rejeter la requête au lieu de la considérer comme une nouvelle tentative de l'opération initiale.

```http
HTTP/2 409 Conflict
Content-Type: application/json
```

```json
{
  "error": {
    "code": "IDEMPOTENCY_KEY_REUSED",
    "message": "La clé d'idempotence a déjà été utilisée avec une requête différente."
  }
}
```

Cette réponse est un exemple proposé. Le code d'erreur définitif et la structure de réponse doivent respecter le contrat d'erreur commun du DWMS.

### 9.4 Requête encore en cours de traitement

Si une deuxième requête arrive alors que la première requête utilisant la même clé est encore en cours de traitement, le service doit appliquer une politique définie. Les approches possibles comprennent le renvoi d'un conflit ou d'une réponse invitant à réessayer plus tard, l'attente brève de la première requête ou le renvoi d'une réponse indiquant l'état de l'opération. L'équipe doit choisir une approche et documenter son code de statut ainsi que les instructions de nouvelle tentative.

### 9.5 Clé manquante ou invalide

Pour une opération où la clé d'idempotence est obligatoire, le serveur doit rejeter toute clé manquante ou mal formée avec une erreur client claire. La question de savoir si la clé est obligatoire pour toutes les opérations POST ou uniquement pour certaines opérations reste une décision à prendre dans le contrat.

## 10. Cycle de vie de la clé d'idempotence

### 10.1 Génération de la clé

- Le client doit générer un identifiant suffisamment unique et imprévisible pour chaque opération logique.
- Le client doit réutiliser la même clé lorsqu'il répète cette opération.
- Le client doit générer une nouvelle clé pour toute opération réellement nouvelle, même si son corps de requête ressemble à celui d'une opération antérieure.
- Le client doit conserver la clé aussi longtemps qu'il peut avoir besoin de réessayer après un délai d'attente ou un redémarrage de l'application.
- La clé ne doit contenir aucun mot de passe, jeton d'accès, renseignement personnel ou autre secret.

### 10.2 Portée de la clé

L'équipe doit définir si une clé est unique par utilisateur, locataire, opération API, point de terminaison ou combinaison de ces éléments. Une portée proposée est l'identité du locataire ou de l'appelant authentifié, associée au nom de l'opération ou à la route. La portée doit être dérivée du contexte d'authentification fiable et non d'un champ d'identité fourni par un client non fiable.

### 10.3 Empreinte de la requête

L'empreinte de la requête sert à déterminer si une clé répétée représente la même requête. L'implémentation doit définir les parties de la requête qui sont incluses, la manière dont le JSON est normalisé et si les en-têtes ou paramètres de requête influencent l'empreinte. Les valeurs variables, telles que les identifiants de traçage, ne devraient généralement pas faire apparaître des requêtes autrement identiques comme différentes.

### 10.4 Expiration et durée de conservation

Les enregistrements d'idempotence ne peuvent pas nécessairement être conservés indéfiniment. L'équipe doit choisir une période de conservation suffisamment longue pour couvrir les nouvelles tentatives prévues par les clients et la récupération opérationnelle. Après expiration, le comportement du système lorsqu'une clé est réutilisée doit être explicite. Une clé expirée ne peut être considérée comme nouvelle que si le contrat et les règles métier l'autorisent.

### 10.5 Nettoyage

Les enregistrements expirés peuvent être supprimés par un processus de nettoyage planifié ou par une fonctionnalité TTL du système de stockage. Le nettoyage ne doit pas supprimer un enregistrement tant que son opération est encore en cours de traitement. L'approche retenue doit être observable et ne doit pas compromettre la garantie d'unicité pendant la période de conservation.

## 11. Communication HTTP et REST

### 11.1 Structure d'une requête HTTP

Une requête HTTP contient une ligne de requête, des en-têtes, une ligne vide et un corps facultatif. La clé d'idempotence est proposée comme en-tête de requête, car elle décrit l'identité de l'opération logique et non la ressource de signalement de déchets elle-même.

### 11.2 Méthodes HTTP et idempotence

| Méthode | Signification | Propriété générale d'idempotence |
|---|---|---|
| GET | Récupérer une ressource | Sûre et idempotente lorsqu'elle est correctement implémentée |
| POST | Créer une ressource ou soumettre une action | Non idempotente par défaut |
| PUT | Remplacer une ressource à une URL connue | Idempotente lorsqu'elle est correctement implémentée |
| PATCH | Mettre à jour partiellement une ressource | Dépend de l'opération de modification |
| DELETE | Supprimer une ressource | Idempotente lorsqu'elle est correctement implémentée |

L'idempotence des méthodes HTTP et les clés d'idempotence au niveau applicatif sont liées, mais ne sont pas identiques. GET, PUT et DELETE sont définies comme ayant une sémantique idempotente lorsqu'elles sont correctement implémentées. Une requête POST n'est pas idempotente par défaut ; une clé au niveau applicatif peut rendre sûre la répétition de certaines opérations POST.

### 11.3 En-têtes proposés

| En-tête | Objectif |
|---|---|
| `Authorization: Bearer <token>` | Transporte le jeton d'accès lorsque l'authentification est requise |
| `Idempotency-Key: <unique-key>` | Identifie une opération logique lors de ses nouvelles tentatives ; le nom exact reste à confirmer |
| `Content-Type: application/json` | Indique le format du corps de la requête |
| `Accept: application/json` | Indique le format de réponse attendu |
| `X-Request-Id: <id>` | Permet de suivre une requête entre les services ; l'en-tête exact reste à confirmer |

### 11.4 Codes de statut HTTP pertinents

| Code | Signification | Utilisation possible |
|---|---|---|
| `200 OK` | Requête réussie | Résultat d'une opération terminée renvoyé, si le contrat choisit ce code pour une répétition |
| `201 Created` | Une ressource a été créée | Première création réussie |
| `400 Bad Request` | Requête mal formée | Clé manquante ou mal formée, si elle est classée comme erreur client |
| `401 Unauthorized` | Authentification absente ou invalide | Aucun jeton d'accès valide |
| `403 Forbidden` | L'appelant n'est pas autorisé | L'appelant ne dispose pas des droits nécessaires |
| `409 Conflict` | La requête entre en conflit avec l'état actuel | Même clé avec une requête différente ou clé déjà en cours de traitement, si cette option est retenue |
| `422 Unprocessable Content` | Le contenu de la requête est invalide | Syntaxe valide, mais valeurs de requête invalides |
| `429 Too Many Requests` | Limite de requêtes dépassée | Le client envoie trop de requêtes |
| `500 Internal Server Error` | Erreur inattendue du serveur | Échec de traitement imprévu |
| `503 Service Unavailable` | Service temporairement indisponible | Le service ne peut pas traiter l'opération pour le moment |

Le code de statut exact pour chaque cas doit être cohérent avec le contrat d'erreur commun du DWMS. L'implémentation doit également définir si les erreurs temporaires laissent la clé réutilisable et comment le client doit effectuer une nouvelle tentative.

### 11.5 Spécification OpenAPI (fragment de contrat proposé)

**La Fonctionnalité 20 a-t-elle besoin d'une spécification OpenAPI ?** La Fonctionnalité 20 n'a normalement pas besoin d'une API autonome distincte si elle ajoute uniquement un comportement d'idempotence à un point de terminaison existant. Toutefois, le document OpenAPI faisant autorité pour le point de terminaison concerné doit décrire l'en-tête d'idempotence, ses exigences ainsi que les réponses de succès et d'erreur correspondantes. Les développeurs clients et les testeurs disposent ainsi d'un contrat commun.

**Évaluation du présent document :** Le brouillon initial décrit les en-têtes HTTP et les codes de statut proposés, mais ne contient pas de véritable spécification OpenAPI (YAML ou JSON). Le fragment ci-dessous comble cette lacune documentaire. Il s'agit d'un contrat illustratif et non d'une confirmation de l'API DWMS actuellement déployée. Avant de considérer ce document comme définitif, le membre IMP doit remplacer le chemin, le schéma de requête, le schéma de réponse, le mécanisme de sécurité et les codes de statut d'exemple par ceux de la Fonctionnalité 18 et de l'API réellement implémentée.

**Remarque :** Les mots-clés OpenAPI, les noms de champs, les noms d'en-têtes, les codes HTTP et les identifiants techniques restent en anglais afin de préserver la validité et la compatibilité de la spécification.

```yaml
openapi: 3.0.3
info:
  title: API de signalement des déchets DWMS
  version: 1.0.0
  description: >
    Fragment OpenAPI illustratif montrant comment documenter l'idempotence
    de la Fonctionnalité 20 sur l'opération de création d'un signalement.
    À aligner sur la Fonctionnalité 18.

paths:
  /api/v1/waste-reports:
    post:
      summary: Créer un signalement de déchets
      description: >
        La clé Idempotency-Key identifie une opération logique de création.
        Le client doit réutiliser la même clé lorsqu'il répète cette opération.
        Toute nouvelle opération logique doit utiliser une nouvelle clé.
      operationId: createWasteReport
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Clé unique générée par le client pour une requête logique.
            Le format, la longueur maximale et la portée de la clé doivent
            être confirmés par l'équipe d'implémentation.
          schema:
            type: string
            minLength: 1
            maxLength: 255
          example: "wr-create-7f8d2c1a"
        - in: header
          name: X-Request-Id
          required: false
          description: Identifiant de corrélation facultatif, si pris en charge.
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateWasteReportRequest"
      responses:
        "201":
          description: Signalement de déchets créé lors de la première requête réussie.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/WasteReport"
        "200":
          description: >
            Résultat déjà obtenu et renvoyé pour une requête répétée.
            À utiliser uniquement si le contrat API convenu choisit 200
            pour le renvoi ; sinon, documenter le statut réellement retenu.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/WasteReport"
        "400":
          description: Clé d'idempotence manquante ou mal formée, si classée comme 400.
        "401":
          description: Authentification absente ou invalide.
        "403":
          description: L'appelant n'est pas autorisé à créer le signalement.
        "409":
          description: >
            La clé est déjà associée à une requête différente ou l'opération
            est actuellement en cours, selon la politique convenue.
        "422":
          description: Le corps de la requête est syntaxiquement valide, mais échoue à la validation.
        "429":
          description: Limite de requêtes dépassée.
        "500":
          description: Erreur inattendue du serveur.
        "503":
          description: Service ou stockage d'idempotence temporairement indisponible.

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateWasteReportRequest:
      type: object
      description: >
        Schéma provisoire uniquement. Remplacer par le schéma de requête officiel
        de la Fonctionnalité 18 ; ne pas considérer ces champs comme le modèle
        de données DWMS confirmé.
      properties:
        description:
          type: string
        location:
          type: object
          additionalProperties: true
      required:
        - description
        - location
    WasteReport:
      type: object
      description: Schéma provisoire de réponse pour le signalement de déchets.
      properties:
        id:
          type: string
        description:
          type: string
      required:
        - id
```

**Décisions OpenAPI à finaliser avant l'intégration :**

1. Confirmer le véritable chemin et l'identifiant d'opération de la Fonctionnalité 18.
2. Réutiliser exactement les schémas de requête et de réponse de la Fonctionnalité 18 ; supprimer les schémas illustratifs ci-dessus.
3. Confirmer que le nom de l'en-tête est bien `Idempotency-Key`, qu'il est obligatoire pour cette opération, ainsi que son format et sa longueur maximale.
4. Confirmer la portée de la clé (par exemple, utilisateur ou locataire authentifié associé à l'opération) et la durée de conservation. Ces règles de comportement doivent être documentées dans la description de l'opération ou dans une description API complémentaire, car OpenAPI ne les applique pas à lui seul.
5. Confirmer les codes de statut et les corps de réponse exacts pour une répétition, une charge utile différente utilisant une clé existante, une requête en cours et les erreurs temporaires.
6. Ajouter ce fragment au fichier OpenAPI de référence du projet au lieu de maintenir une deuxième définition API susceptible d'entrer en conflit. Si le projet ne possède pas encore de fichier OpenAPI, se coordonner avec IMP pour en définir l'emplacement et le responsable.

## 12. Considérations relatives à la persistance et à la cohérence

L'enregistrement d'idempotence et l'opération métier doivent être coordonnés afin qu'un arrêt brutal ne laisse pas un signalement créé sans résultat d'idempotence correspondant, ni un enregistrement d'idempotence marqué comme terminé sans le signalement prévu.

Lorsque cela est pris en charge, utiliser une transaction de base de données pour enregistrer atomiquement le résultat métier et le résultat d'idempotence.

Si l'opération implique plusieurs services, définir la gestion des nouvelles tentatives et des échecs partiels ; ne pas supposer qu'une seule transaction de base de données couvre l'ensemble du processus distribué.

Appliquer l'unicité de la portée de clé convenue au niveau de la persistance, et pas uniquement au moyen d'une vérification préalable au niveau de l'application.

Utiliser une réservation ou un verrouillage atomique afin que deux requêtes simultanées ne puissent pas traiter la même nouvelle clé.

Définir la récupération des enregistrements laissés à l'état `IN_PROGRESS` après l'arrêt d'un processus.

Ne pas stocker davantage de données de réponse que nécessaire pour reproduire le résultat convenu en toute sécurité.

La technologie de base de données, la limite des transactions, la stratégie de verrouillage et le mécanisme de récupération sont des décisions d'implémentation qui doivent être confirmées avec le membre IMP.

## 13. Validation et gestion des erreurs

Le gestionnaire d'idempotence doit valider la clé et la requête avant de s'appuyer sur un résultat stocké. L'ordre de l'authentification, de l'autorisation, de la validation de la requête et de la recherche d'idempotence doit être documenté afin que le renvoi d'une réponse ne contourne pas les exigences de sécurité actuelles.

- Rejeter les clés manquantes lorsque le contrat du point de terminaison en exige une.
- Rejeter les clés qui dépassent la longueur convenue ou qui ne respectent pas le format autorisé.
- Comparer l'empreinte de la requête lorsqu'une clé existe déjà.
- Renvoyer un conflit lorsqu'une clé est réutilisée avec une requête différente, conformément au contrat d'erreur approuvé.
- Gérer de manière cohérente les requêtes en cours de traitement.
- Définir les échecs qui sont stockés et renvoyés, ainsi que ceux qui permettent au client de réessayer le traitement.
- Renvoyer une structure d'erreur cohérente sans exposer de traces d'exécution, de détails de base de données ou de secrets.
- Inclure un identifiant de requête ou de corrélation lorsqu'il est pris en charge afin de faciliter le diagnostic des échecs.

Une décision importante consiste à déterminer si les erreurs de validation sont enregistrées avec la clé. L'équipe doit le préciser explicitement. Par exemple, une requête rejetée avant le début de l'opération métier peut être corrigée et soumise avec une nouvelle clé, tandis qu'une opération métier terminée ne doit pas être répétée.

## 14. Considérations de sécurité

- Authentifier l'appelant avant d'utiliser son identité pour définir la portée d'une clé d'idempotence.
- Appliquer les contrôles d'autorisation à la ressource et à l'opération demandées, y compris lors du renvoi d'une réponse stockée.
- Déduire la portée du locataire ou de l'utilisateur à partir du contexte d'authentification fiable côté serveur, et non de champs arbitraires de la requête.
- Empêcher un locataire de lire ou de récupérer le résultat d'idempotence d'un autre locataire.
- Éviter de journaliser les jetons d'accès bruts, les secrets ou les données personnelles non nécessaires.
- Protéger le stockage d'idempotence avec les mêmes contrôles d'accès et garanties opérationnelles que les autres données de l'application.
- Envisager des limites concernant la longueur des clés, la taille des requêtes et leur fréquence afin de réduire les abus.
- Ne pas permettre à une clé d'idempotence de servir d'identifiant d'authentification.
- Définir si les champs de réponse sensibles sont stockés, masqués ou reconstruits lors d'une répétition.

La méthode d'authentification et les règles d'isolation des locataires doivent être conformes à la Fonctionnalité 12 et à l'architecture de sécurité du DWMS.

## 15. Observabilité et contrôles de santé

Le comportement d'idempotence doit être observable sans exposer le contenu sensible des requêtes.

- Enregistrer si une requête correspond à une première opération, à une répétition, à un conflit de clé ou à un doublon en cours de traitement.
- Utiliser des identifiants de corrélation ou de requête pour suivre les tentatives associées.
- Surveiller la disponibilité et la latence du stockage d'idempotence.
- Surveiller le nombre de nouvelles tentatives en doublon, de conflits de clés et d'enregistrements `IN_PROGRESS` obsolètes.
- Fournir un contrôle de disponibilité approprié pour les dépendances nécessaires au traitement des opérations idempotentes.
- Définir le comportement lorsque le stockage d'idempotence est indisponible ; le système ne doit pas contourner silencieusement la protection si cela risque de créer des opérations métier en double.

Les métriques exactes, les points de terminaison de santé, les seuils d'alerte et le format de journalisation doivent être confirmés par l'équipe d'implémentation.

## 16. Intégration et dépendances

| Fonctionnalité / composant | Relation avec la Fonctionnalité 20 | Coordination requise |
|---|---|---|
| Fonctionnalité 18 — API Waste Report | Fournit l'opération de création de signalement qui peut utiliser la protection d'idempotence | Confirmer le point de terminaison, le schéma de requête, la réponse de succès et le contrat d'erreur |
| Fonctionnalité 12 — Connexion et renouvellement JWT | Fournit l'identité authentifiée utilisée pour définir la portée des requêtes | Confirmer les revendications fiables d'identité de l'utilisateur et du locataire ainsi que les exigences d'autorisation |
| Fonctionnalité 2 — Pipeline CI | Permet la validation automatisée de l'implémentation et des tests | S'assurer que les tests d'idempotence sont exécutés dans le pipeline du projet |
| Fonctionnalité 19 — Photo Attach | Peut impliquer des opérations de pièces jointes associées à un signalement | Décider si le téléversement de photos nécessite son propre comportement d'idempotence ou s'il dépend du processus du signalement |
| Fonctionnalité 21 — Schéma PostGIS et initialisation | Peut affecter la persistance et les transactions de création de signalements | Coordonner les limites de la base de données et les identifiants des ressources |
| API Gateway | Achemine les requêtes et peut transférer les en-têtes | S'assurer que l'en-tête d'idempotence est conservé et n'est pas réécrit de manière incohérente |
| Stockage d'idempotence | Stocke les clés et les résultats des opérations | Confirmer le responsable du stockage, sa disponibilité et la politique de conservation |

La Fonctionnalité 20 doit se coordonner avec la Fonctionnalité 18 et la dépendance d'authentification. L'ordre exact des dépendances et les exigences de disponibilité doivent être vérifiés dans le catalogue des fonctionnalités et dans `docs/architecture/ready-set.md` dès que ce fichier sera disponible.

## 17. Considérations relatives aux tests et procédure destinée au testeur

### 17.1 Tests du comportement de base

- Soumettre une requête valide avec une nouvelle clé d'idempotence et vérifier que l'opération réussit.
- Répéter la même requête avec la même clé et vérifier qu'aucune ressource en double n'est créée.
- Vérifier que la requête répétée renvoie le résultat initial convenu.
- Soumettre le même contenu avec une clé différente et vérifier qu'il est traité comme une nouvelle opération logique lorsque cela est autorisé.
- Soumettre une requête sans clé lorsque celle-ci est obligatoire et vérifier l'erreur attendue.
- Soumettre une clé mal formée ou trop longue et vérifier le comportement de validation.

### 17.2 Tests de conflit et de concurrence

- Réutiliser une clé existante avec un contenu différent et vérifier la réponse de conflit convenue.
- Envoyer deux requêtes simultanées avec la même clé et le même contenu ; vérifier qu'une seule opération métier est exécutée.
- Envoyer simultanément des requêtes avec la même clé, mais des contenus différents ; vérifier qu'une seule requête peut réserver la clé et que l'autre reçoit le conflit convenu.
- Vérifier que les requêtes concurrentes ne peuvent pas contourner la contrainte d'unicité de la base de données.

### 17.3 Tests d'échec et de récupération

- Simuler un délai d'attente après que le serveur a terminé l'opération ; réessayer avec la même clé et vérifier qu'aucun doublon n'est créé.
- Simuler un échec avant le début de l'opération métier et vérifier le comportement de nouvelle tentative documenté.
- Simuler un arrêt brutal pendant le traitement et vérifier la récupération d'un enregistrement `IN_PROGRESS`.
- Simuler une indisponibilité du stockage d'idempotence et vérifier que le service respecte la politique de sécurité approuvée.
- Vérifier que l'expiration et le nettoyage ne suppriment pas les enregistrements actifs.
- Vérifier qu'une clé se comporte comme documenté après sa période de conservation.

### 17.4 Tests de sécurité

- Vérifier qu'un locataire ne peut pas récupérer ou renvoyer le résultat d'un autre locataire.
- Vérifier que l'authentification est obligatoire lorsqu'elle est spécifiée.
- Vérifier qu'un appelant ne peut pas utiliser une clé pour contourner l'autorisation.
- Vérifier que les journaux ne contiennent ni jetons d'accès ni données sensibles du corps des requêtes.
- Vérifier que les en-têtes de requête sont traités de manière cohérente à travers l'API Gateway.

### 17.5 Procédure d'exécution des tests par le testeur

Cette procédure fournit au membre TEST une séquence de tests manuels reproductible. Les mêmes scénarios doivent être automatisés lorsque le framework de test du projet le permet. Exécuter les tests uniquement dans un environnement local ou de test désigné, avec des identifiants et des données de test.

#### A. Prérequis et configuration des tests

1. Obtenir la version déployée de la Fonctionnalité 20 ainsi que le contrat API / document OpenAPI approuvé de la Fonctionnalité 18.
2. Confirmer le point de terminaison exact de création d'un signalement, les champs obligatoires de la requête, la méthode d'authentification, le nom et le format de l'en-tête d'idempotence, la portée de la clé, la réponse en cas de répétition, la réponse en cas de conflit, la réponse en cas de traitement en cours et la période de conservation. Ne pas déduire ces valeurs du fragment OpenAPI illustratif.
3. Obtenir un utilisateur ou jeton de test valide et, si nécessaire, un deuxième utilisateur ou locataire pour vérifier l'isolation.
4. Préparer un corps de requête valide pour un signalement de déchets et noter le schéma de réponse attendu.
5. Préparer une clé d'idempotence unique pour chaque nouvelle opération logique. Conserver la même clé lors de la répétition d'une même opération logique.
6. Utiliser un client API tel que Postman ou le client de test automatisé du projet. Pour chaque cas, enregistrer la requête, le code de statut de la réponse, le corps de réponse, les en-têtes de réponse, l'identifiant du signalement et les journaux pertinents du serveur ou des tests.
7. S'assurer que le testeur peut consulter les enregistrements de signalement dans la base de données de test ou via une API autorisée afin de détecter la création de doublons.

#### B. Test d'idempotence de base

**Test 1 — Première requête avec une nouvelle clé**

- Envoyer une requête POST authentifiée et valide au point de terminaison confirmé de création de signalement, avec une nouvelle `Idempotency-Key` et le corps JSON préparé.
- Résultat attendu : la requête réussit conformément au contrat approuvé (le brouillon propose `201 Created` pour la première création réussie) ; un seul signalement est créé et la réponse contient son identifiant.
- Enregistrer la clé et l'identifiant du signalement.

**Test 2 — Répétition exacte avec la même clé et le même corps**

- Renvoyer exactement la même requête, avec la même clé et le même corps.
- Résultat attendu : aucun deuxième signalement n'est créé. L'API renvoie le résultat initial ou la réponse de répétition spécifiquement documentée. Comparer l'identifiant du signalement et la sémantique de la réponse avec le Test 1.
- Vérifier dans le stockage persistant ou via l'API qu'un seul signalement existe pour cette opération logique.

**Test 3 — Même corps avec une clé différente**

- Envoyer le même corps valide en utilisant une nouvelle clé d'idempotence.
- Résultat attendu : la requête est traitée comme une nouvelle opération logique si les règles métier l'autorisent ; un deuxième signalement peut être créé avec un identifiant différent. Cela confirme que le système utilise la clé, et non la seule égalité du corps, pour identifier une nouvelle tentative.

#### C. Tests de validation et de conflit

**Test 4 — Clé manquante**

- Omettre l'en-tête d'idempotence.
- Résultat attendu : l'erreur documentée pour clé manquante est renvoyée si le point de terminaison exige cet en-tête ; aucun signalement n'est créé.

**Test 5 — Clé mal formée ou trop longue**

- Envoyer une clé vide, de format invalide ou dépassant la limite (en utilisant les limites confirmées par IMP).
- Résultat attendu : l'erreur de validation documentée est renvoyée ; aucun signalement non prévu n'est créé.

**Test 6 — Même clé avec un corps différent**

- Réutiliser une clé provenant d'une requête réussie et terminée, mais modifier un ou plusieurs champs métier du corps JSON.
- Résultat attendu : l'API renvoie la réponse de conflit convenue (le brouillon propose `409 Conflict`) et ne crée ni ne modifie un autre signalement.

#### D. Test de concurrence

**Test 7 — Deux requêtes simultanées avec la même clé et le même corps**

- Préparer deux requêtes identiques avec la même nouvelle clé.
- Les lancer aussi simultanément que possible à l'aide d'un exécuteur parallèle ou d'un test automatisé de concurrence.
- Résultat attendu : une seule opération métier est exécutée. L'autre requête reçoit la réponse de répétition, de traitement en cours ou de conflit convenue. Vérifier qu'un seul signalement existe.

**Test 8 — Deux requêtes simultanées avec la même clé, mais des corps différents**

- Lancer simultanément deux requêtes utilisant la même nouvelle clé, mais des corps différents.
- Résultat attendu : au maximum, une requête réserve et traite la clé. L'autre reçoit la réponse de conflit ou de traitement en cours convenue. La clé stockée ne doit pas être associée à deux résultats différents.

#### E. Tests d'échec, de récupération et d'expiration

**Test 9 — Délai d'attente du client après la fin du traitement par le serveur**

- Provoquer un délai d'attente du client ou interrompre la réception de la réponse après que le serveur a terminé l'opération (utiliser un environnement de test contrôlé).
- Réessayer avec la même clé et le même corps.
- Résultat attendu : le résultat initial est renvoyé et aucun signalement en double n'est créé.

**Test 10 — Échec avant le traitement métier**

- Simuler un échec documenté avant le début de l'opération de signalement.
- Réessayer avec la même clé conformément à la politique d'échec convenue.
- Résultat attendu : le comportement correspond au contrat : soit la clé reste réutilisable pour une nouvelle tentative, soit l'échec enregistré est renvoyé. Noter le résultat observé.

**Test 11 — Récupération d'une opération interrompue ou en cours**

- Utiliser une injection de panne contrôlée ou un point d'extension de test pour interrompre le traitement après la réservation de la clé, mais avant la fin de l'opération.
- Réessayer et examiner l'état de l'opération.
- Résultat attendu : le système respecte sa politique documentée de traitement en cours et de récupération ; il ne doit ni créer deux signalements ni laisser une réservation obsolète impossible à récupérer.

**Test 12 — Indisponibilité du stockage d'idempotence**

- Dans un environnement de test contrôlé, rendre le stockage d'idempotence indisponible.
- Soumettre une requête.
- Résultat attendu : le service respecte la politique de sécurité approuvée et ne contourne pas silencieusement la protection d'idempotence si cela risque de créer des doublons.

**Test 13 — Conservation et expiration**

- Utiliser une période de conservation courte configurée pour les tests ou une horloge de test approuvée.
- Vérifier qu'une clé est considérée comme un doublon pendant la période de conservation.
- Vérifier le comportement documenté après expiration et confirmer que le nettoyage ne supprime aucun enregistrement actif ou en cours de traitement.

#### F. Tests de sécurité et d'intégration

**Test 14 — Authentification et autorisation**

- Soumettre une requête sans jeton, avec un jeton invalide et avec un jeton valide ne disposant pas de l'autorisation requise.
- Résultat attendu : les réponses `401` / `403` documentées sont renvoyées et aucun signalement ni résultat de répétition non autorisé n'est exposé.

**Test 15 — Isolation des utilisateurs et des locataires**

- Créer un résultat avec les identifiants et la clé de l'Utilisateur / Locataire A.
- Tenter d'utiliser ou de répéter cette clé avec les identifiants de l'Utilisateur / Locataire B.
- Résultat attendu : l'Utilisateur / Locataire B ne peut ni récupérer, ni répéter, ni modifier le résultat d'idempotence de A.

**Test 16 — Transmission de l'en-tête par la passerelle**

- Envoyer la requête à travers la route normale de l'API Gateway.
- Vérifier que l'en-tête d'idempotence atteint le service sans modification et que les nouvelles tentatives à travers la passerelle conservent la même clé logique.
- Résultat attendu : le routage de la passerelle ne supprime pas, ne remplace pas et ne réécrit pas la clé de manière incohérente.

**Test 17 — Données sensibles dans les journaux**

- Exécuter une requête réussie ainsi qu'une requête produisant une erreur ou une répétition.
- Examiner les journaux de l'application et de la passerelle.
- Résultat attendu : les jetons d'accès, les secrets et les données sensibles non nécessaires du corps des requêtes ne sont pas journalisés.

#### G. Preuves de test et enregistrement des résultats (réussite/échec)

Pour chaque test, consigner :

- Identifiant du cas de test et date/heure.
- Version de la compilation et environnement.
- Point de terminaison et méthode HTTP.
- Utilisateur / locataire de test (utiliser des identifiants de test non sensibles).
- Clé d'idempotence (la masquer si la politique du projet l'exige).
- Corps de la requête ou référence sécurisée aux données de test.
- Résultat attendu et code de statut / corps réellement obtenu.
- Identifiant(s) du ou des signalements créés et nombre d'enregistrements persistés.
- Identifiant de corrélation / requête pertinent et référence du journal.
- RÉSULTAT RÉUSSI / ÉCHOUÉ et référence du défaut ou du ticket.

Un test ne réussit que lorsque le comportement observé correspond au contrat API approuvé et que la vérification de la persistance confirme qu'une opération logique répétée n'a pas créé de doublon. Marquer un cas comme **BLOQUÉ** au lieu de deviner lorsqu'une décision API ou une capacité de l'environnement de test n'a pas encore été convenue ou fournie.

#### H. Conditions minimales de validation avant livraison

Avant que le membre TEST ne donne son approbation, les éléments suivants doivent réussir :

- La première requête réussit et son résultat est enregistré.
- Une répétition exacte renvoie le résultat convenu sans créer de doublon.
- Une même clé utilisée avec un contenu modifié est rejetée conformément aux spécifications.
- Des requêtes doublons simultanées ne produisent qu'une seule opération métier.
- Les nouvelles tentatives après échec et la récupération des opérations en cours respectent la politique convenue.
- Le comportement d'expiration et de nettoyage correspond à la politique de conservation.
- L'authentification, l'autorisation et l'isolation des locataires sont appliquées.
- Les tests automatisés sont exécutés dans le pipeline CI du projet.

## 18. Critères d'acceptation préliminaires

- Le contrat API faisant autorité identifie les opérations qui nécessitent l'idempotence.
- Le nom, le format, la longueur maximale et la portée de l'en-tête de clé sont documentés.
- Une nouvelle requête valide est traitée et son résultat est enregistré.
- Une requête répétée avec la même clé et la même requête ne duplique pas l'opération métier.
- Une clé répétée avec une requête différente est traitée selon le comportement de conflit convenu.
- Des requêtes simultanées utilisant la même clé ne peuvent pas exécuter l'opération plus d'une fois.
- Le système définit et teste le comportement des opérations en cours et des opérations échouées.
- La période de conservation et la politique de nettoyage sont documentées et implémentées.
- L'authentification et l'isolation des locataires sont appliquées lors de la recherche des enregistrements d'idempotence.
- Les tests automatisés couvrent les scénarios convenus de réussite, de nouvelle tentative, de conflit, de concurrence, d'échec et d'expiration.
- La documentation correspond à l'implémentation et au contrat API faisant autorité.

Ces critères sont préliminaires et doivent être alignés sur la définition officielle de « terminé » de la fonctionnalité.

## 19. Questions ouvertes et décisions à confirmer

1. Quelles opérations API exactes doivent prendre en charge l'idempotence dans la Fonctionnalité 20 ?
2. L'en-tête de requête proposé porte-t-il exactement le nom `Idempotency-Key` ?
3. Quel format de clé et quelle longueur maximale sont autorisés ?
4. La clé est-elle définie par utilisateur, locataire, opération, point de terminaison ou combinaison de ces éléments ?
5. Comment l'empreinte de la requête est-elle calculée et quels champs de la requête sont inclus ?
6. Que se passe-t-il lorsque la même clé est utilisée avec un contenu différent ?
7. Quelle réponse est renvoyée lorsque la première requête est encore en cours de traitement ?
8. Une répétition renvoie-t-elle le code de statut, les en-têtes et le corps d'origine, ou une réponse de répétition définie ?
9. Quels échecs sont enregistrés et lesquels autorisent une nouvelle tentative de l'opération ?
10. Quelle est la période de conservation des clés d'idempotence ?
11. Que se passe-t-il lorsqu'une clé expirée est réutilisée ?
12. Quelle technologie de stockage et quelle contrainte d'unicité seront utilisées ?
13. Comment les enregistrements `IN_PROGRESS` obsolètes sont-ils récupérés ?
14. Comment garantir la cohérence entre l'enregistrement d'idempotence et la création du signalement ?
15. Que se passe-t-il si le stockage d'idempotence est indisponible ?
16. Comment l'isolation des locataires et l'autorisation sont-elles appliquées aux résultats renvoyés ?
17. Le téléversement de photos de la Fonctionnalité 19 nécessite-t-il des clés d'idempotence distinctes ?
18. Les messages de télémétrie MQTT sont-ils inclus dans la Fonctionnalité 20 ou gérés par un mécanisme de déduplication distinct ?
19. Quelles métriques et quels contrôles de santé sont nécessaires ?
20. Quels sont les critères d'acceptation définitifs et les tests automatisés obligatoires ?

## 20. Organisation du travail au sein du Groupe 4

La Fonctionnalité 20 est répartie entre trois rôles complémentaires : l'implémentation (IMP), les tests (TEST) et la documentation (DOC). Chaque membre est responsable d'une contribution distincte tout en se coordonnant autour d'un contrat de fonctionnalité commun.

### 20.1 Répartition des rôles

| Rôle | Responsabilité principale | Premier livrable attendu dans les 48 heures |
|---|---|---|
| IMP — Implémenteur | Implémente le mécanisme d'idempotence et maintient son contrat API ou d'architecture | Modification de l'implémentation / du contrat, selon les règles du projet |
| TEST — Testeur | Définit et vérifie le comportement attendu, y compris les nouvelles tentatives et la concurrence | Test en échec |
| DOC — Documentaliste | Documente le flux de travail, les décisions d'architecture, l'intégration et l'utilisation | Plan du tutoriel contenant uniquement les titres, si les règles du cours l'exigent |

### 20.2 Noms de branches confirmés

| Rôle / objectif | Branche |
|---|---|
| DOC — Documentation | `docs/obj1/idempotency-adr` |
| IMP — Implémentation | `feat/obj1/idempotency` |
| TEST — Tests | `test/obj1/idemptency` |

Les noms de branches ci-dessus sont reproduits tels qu'ils ont été fournis. En particulier, l'orthographe de la branche de test est `idemptency` ; vérifier auprès de l'équipe du dépôt si cela est intentionnel avant de la créer ou de la référencer.

### 20.3 Flux de collaboration recommandé

1. Vérifier que la Fonctionnalité 20 figure dans le « ready set » et que ses dépendances sont satisfaites.
2. Lire la définition de la fonctionnalité, les règles d'architecture et les contrats API pertinents.
3. Convenir des points de terminaison et des opérations couverts par l'idempotence.
4. Demander à IMP de confirmer l'en-tête de clé, la portée, l'empreinte, le stockage, la concurrence et les décisions de conservation.
5. Demander à TEST de dériver les cas de test du contrat convenu, notamment les requêtes simultanées et la récupération après échec.
6. Demander à DOC de documenter le comportement confirmé et d'indiquer clairement les décisions non résolues comme étant « à déterminer » (TBD).
7. Examiner les modifications ensemble et s'assurer que l'implémentation, les tests et la documentation décrivent le même comportement.
8. Soumettre des pull requests distinctes à partir des branches désignées, en respectant les règles de revue du dépôt.
9. Mettre à jour le guide chaque fois que le contrat API ou l'implémentation change.

### 20.4 Responsabilité pratique du membre DOC

Le membre DOC ne doit pas présenter des détails techniques proposés comme des faits déjà implémentés. Le premier livrable dans les 48 heures peut devoir contenir uniquement des titres conformément aux règles du cours ; ce guide plus complet est un document de conception préliminaire destiné à la discussion de l'équipe et doit être aligné sur les exigences officielles du livrable.

## 21. Plan de documentation

1. Vérifier les exigences du « ready set » et les dépendances sur la branche principale.
2. Examiner la définition de la Fonctionnalité 20 et le contrat API pertinent de la Fonctionnalité 18.
3. Préparer le plan documentaire requis sur `docs/obj1/idempotency-adr`.
4. Rencontrer le membre IMP pour confirmer le format de la clé, sa portée, le calcul de l'empreinte, la persistance, la concurrence et les décisions de conservation.
5. Se coordonner avec le membre TEST pour s'assurer que le guide décrit un comportement attendu pouvant être testé.
6. Développer le plan pour en faire le Guide d'architecture et d'implémentation de l'idempotence.
7. Ajouter des liens vers le contrat OpenAPI faisant autorité et le document de décision d'architecture (ADR) lorsqu'ils seront disponibles.
8. Réviser le guide lorsque l'implémentation et les tests automatisés seront disponibles.
9. Ne marquer le document comme définitif qu'après examen de l'équipe et confirmation par rapport au comportement réel.

## 22. Références

- Dépôt GitHub du DWMS : https://github.com/sas-bergson/Distributed-Waste-Management-System
- Fichier README.md du projet.
- Fichier SUB_MODULES.md / catalogue des fonctionnalités du projet.
- Fichier CONTRIBUTING.md du projet.
- `docs/architecture/ready-set.md` (à examiner lorsqu'il sera disponible sur la branche principale).
- Fonctionnalité 18 — Documentation de l'API Waste Report et contrat OpenAPI, lorsqu'ils seront disponibles.
- Fonctionnalité 12 — Documentation de la connexion et du renouvellement JWT.
- Fonctionnalité 2 — Documentation du pipeline CI.
- Branches d'implémentation et de test de la Fonctionnalité 20 : `feat/obj1/idempotency` et `test/obj1/idemptency`.

## 23. Statut du document

**Guide préliminaire de conception et de documentation — soumis à l'examen du groupe**

Ce document vise à soutenir les discussions et la coordination entre les membres IMP, TEST et DOC du Groupe 4 pour la Fonctionnalité 20 — Idempotence. Il ne remplace ni le contrat API faisant autorité, ni le document de décision d'architecture, ni l'implémentation, ni les tests automatisés. Tout point de terminaison, en-tête, format de clé, portée, algorithme d'empreinte, mécanisme de stockage, période de conservation, politique de concurrence ou réponse d'erreur non confirmé doit être validé avant l'implémentation et la publication de la documentation définitive du projet.
