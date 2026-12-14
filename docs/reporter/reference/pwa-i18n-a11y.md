# PWA, Internationalisation (i18n) et Accessibilité (Fonctionnalité 44)

Service : `reporter` · Propriétaire (IMP) : Odile-hol (`@Odile-hol`) · Statut : brouillon

## Objectif

La Fonctionnalité 44 ajoute la prise en charge Progressive Web App (PWA), l'internationalisation en anglais (`en`) et en français (`fr`), ainsi que l'accessibilité (conformité WCAG AA) au frontend **Reporter** (`TypeScript`, `React 18 + Vite`, `TanStack Query`, `react-hook-form`) pour l'Objectif 1 de DWMS. Elle permet aux citoyens, agents de terrain et opérateurs de soumettre des signalements de lieux de déchets même avec une connectivité mobile instable, de changer de langue sans rechargement complet et de naviguer efficacement au clavier ou avec un lecteur d'écran.

## Où il s'intègre
```mermaid
flowchart LR
    User["Citoyen / Agent terrain"] <--> PWA["Reporter PWA (UI, i18n en/fr, a11y)"]
    PWA <--> SW["Service Worker & File hors ligne"]
    PWA --> Gateway["Passerelle API DWMS"]
    Gateway --> Locations["Services Locations (Obj. 1)"]
    Locations --> DB[("PostgreSQL + PostGIS / Redis / MQTT")]
```
Le frontend **Reporter** se situe à l'entrée de la collecte des données (Objectif 1) et communique avec les composants suivants :

* **Utilisateur (citoyen / agent de terrain) ↔ Interface Reporter PWA** : l'utilisateur saisit les signalements, niveaux de remplissage et types de déchets puis consulte les messages localisés ; l'interface affiche les vues, les retours accessibles (`lang`, `aria-label`, zones dynamiques) et l'état de synchronisation.
* **Interface Reporter PWA ↔ Service Worker et file hors ligne** : l'interface met en cache les ressources statiques et dépose les signalements en attente lorsque le réseau est indisponible ; le Service Worker sert les ressources en cache et renvoie les données mises en file lorsque la connexion revient.
* **Interface Reporter PWA → Passerelle API / services DWMS (Objectif 1)** : envoi des requêtes authentifiées de soumission et de synchronisation des signalements vers le backend DWMS (alimentant ensuite PostgreSQL + PostGIS, Redis et le courtier MQTT selon les flux du système).

## API

Le contrat OpenAPI de la fonctionnalité est intégré ci-dessous depuis `docs/api/reporter-pwa.yaml` :

<swagger-ui src="../../api/reporter-pwa.yaml"/>

### Cas non couverts directement par la spécification OpenAPI

* **Ordre** : le rejeu des signalements mis en file hors ligne suit l'ordre chronologique local de création côté client, qui peut différer de l'ordre d'arrivée effectif côté serveur en cas de reconnexion différée.
* **Pagination** : la synchronisation locale et les consultations hors ligne ne gèrent pas la pagination serveur distante tant que la liaison réseau n'est pas rétablie.
* **Idempotence** : chaque signalement mis en file hors ligne doit porter un identifiant de requête ou d'idempotence généré côté client (lorsque pris en charge par l'endpoint cible) afin d'éviter la création de doublons lors des nouvelles tentatives après coupure réseau.
* **Limites de débit** : le client applique une attente et une reprise progressive (`backoff`) côté navigateur en cas de limitation de débit, sans garantir de quota global défini uniquement par la spécification OpenAPI statique.

## Modèle de données

Cette fonctionnalité s'exécute côté frontend (`IMP`) : elle ne gère pas directement de tables ni d'index PostgreSQL + PostGIS, et le service ne lit jamais la base de données d'un autre service. Elle manipule les ressources et structures locales suivantes :

* **Manifeste PWA (`manifest.webmanifest`)** : définit le nom de l'application, l'URL de démarrage, le mode d'affichage, les icônes et les couleurs du thème pour l'installation.
* **Dictionnaires de traduction (`locales/en.json`, `locales/fr.json`)** : paires clé-valeur pour les libellés d'interface, messages d'aide, validations de formulaire et attributs d'accessibilité.
* **Cache Service Worker & file locale hors ligne** : ressources statiques mises en cache (Cache Storage) et charges utiles de signalement en attente (coordonnées/lieu, niveau de remplissage, type de déchet, horodatage et identifiants de test fictifs) conservées localement jusqu'à la synchronisation avec l'API.

## Configuration

Variable | Obligatoire | Par défaut | Signification
--- | --- | --- | ---
`REPORTER_DEFAULT_LOCALE` | non | `en` | Langue par défaut de l'interface (`en` ou `fr`).
`REPORTER_SUPPORTED_LOCALES` | non | `en,fr` | Liste des langues activées dans l'application.
`REPORTER_API_BASE_URL` | oui | `aucun` | URL de base de l'API DWMS utilisée pour envoyer les signalements.
`REPORTER_CACHE_VERSION` | non | `dwms-reporter-v1` | Identifiant de version du cache géré par le Service Worker.

## Erreurs

Code | Statut HTTP | Quand
--- | --- | ---
`VALIDATION_ERROR` | `400` | Un champ obligatoire ou une valeur (lieu, type de déchet, niveau de remplissage) est absent ou invalide ; l'erreur est signalée de façon accessible sur le champ concerné.
`UNAUTHORIZED` | `401` | Le jeton d'authentification est absent ou expiré ; l'utilisateur est invité à se reconnecter avant de renvoyer les données.
`RATE_LIMITED` | `429` | Trop de requêtes ont été envoyées ; le client patiente avant de réessayer.
`UPSTREAM_UNAVAILABLE` | `502` / `503` | Le serveur ou la passerelle est temporairement indisponible ; le signalement reste conservé localement pour un rejeu ultérieur.
`INTERNAL_ERROR` | `500` | Une erreur interne inattendue s'est produite côté serveur ; un message localisé informe l'utilisateur et permet un nouvel essai.

## Exécuter et tester localement

```bash
# 1. Installer les dépendances de documentation et vérifier la compilation stricte MkDocs
python -m pip install -r docs/requirements.txt
mkdocs build --strict

# 2. Prévisualiser le site de documentation localement (optionnel)
mkdocs serve
