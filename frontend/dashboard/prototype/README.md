# Livrable IMP — Vue cartographique et filtres (CARD)
- **Projet :** Distributed Waste Management System (DWMS)
- **Fonctionnalité 40 :** Map view & filters · **Objectif :** 2
- **Branche :** `feat/obj2/fe-map` · **Dépendance :** fonctionnalité 24 (viewport) · **Semaine :** W5
- **Auteur (IMP) :** Djoanddjo (identifiant GitHub) · **Date :** 14/12/2026

---

## 1. État de la checklist

« Vérifié » : contrôlé dans un navigateur sans écran (Chromium), le 14/12/2026.
« À faire » : action qui reste à mener par l'auteur ou l'équipe.

| Critère | État | Preuve / action |
|---|---|---|
| Code source disponible sur GitHub | Fait | Branche `feat/obj2/fe-map` du fork Djoanddjo, commit `9330b43` |
| La carte OpenStreetMap s'affiche | À confirmer | Carte Leaflet initialisée et tuiles demandées ; les tuiles n'ont pas pu être chargées dans l'environnement de test |
| Marqueurs avec les bonnes catégories | Vérifié | 6 marqueurs ; lettre A, É, S ou C ajoutée, couleur = état |
| Recherche par nom | Vérifié | « marché » : 1 résultat ; « zzz » : message « Aucun résultat » (la recherche porte aussi sur l'adresse) |
| Filtres par catégorie | Vérifié | Administration 2, Éducation 2, Santé 1, Commerce 1 |
| Filtre Actif / Inactif | Vérifié | Actif 4, Inactif 2 |
| Bouton Réinitialiser | Vérifié | Ajouté ; restaure les 6 points, la recherche et les deux listes |
| Informations au clic | Vérifié | Popup et panneau de détails ; clic dans la liste également |
| Code testé localement | À faire | Testé en environnement automatisé ; à refaire sur votre machine |
| Bugs signalés par TEST corrigés ou documentés | À faire | Aucun rapport TEST reçu à ce jour (section 3) |
| Pull Request ouverte et décrite | Fait | [Pull Request #335](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/335) |
| DOC a reçu les informations | À faire | Transmettre ce document |
| Instructions de lancement fournies | Fait | Section 2 |
| Intégrée et vérifiée avec le reste du projet | Non fait | Le dépôt cloné ne contient pas encore de dossier `frontend/` ni `services/` |

---

## 2. Instructions de lancement

**Prérequis :** un navigateur récent et une connexion Internet (Leaflet 1.9.4 depuis unpkg, tuiles OpenStreetMap). Aucune installation.

Depuis le dossier `frontend/dashboard/prototype/` :

```bash
python3 -m http.server 8000
```

Ouvrir ensuite <http://localhost:8000/CARD.html>.

Passer par un serveur local est préférable à l'ouverture directe du fichier, les serveurs de tuiles OpenStreetMap pouvant refuser les requêtes sans référent.

---

## 3. Corrections et limites connues

- **Ajouté :** bouton Réinitialiser (absent de la version initiale).
- **Ajouté :** catégorie lisible sur chaque marqueur, avec légende.
- **Retiré :** une ligne qui réaffectait la latitude de l'hôpital à la même valeur.
- Données d'exemple codées en dur (6 points) ; coordonnées à vérifier sur le terrain.
- Aucun appel à l'API viewport (fonctionnalité 24).
- Les textes sont insérés avec `innerHTML` : à échapper avant de brancher des données réelles.
- Aucun test unitaire livré (prévu pour le rôle IMP dans `SUB_MODULES.md`).

### Bugs signalés par TEST

| Bug | Statut | Correction ou justification |
|---|---|---|
| *(aucun à ce jour)* | à compléter | à compléter |

---

## 4. Écarts avec les spécifications du dépôt

Cette page est un prototype autonome. À valider avec l'enseignant ou le relecteur avant de la présenter comme version finale.

| Attendu par le dépôt | Prototype actuel |
|---|---|
| React 18, Vite, TypeScript dans `frontend/dashboard/` | HTML et JavaScript seuls |
| MapLibre GL JS (`CONTRIBUTING.md` ; le README cite aussi Leaflet) | Leaflet 1.9.4 |
| Couleurs issues de `palette.json`, jamais codées en dur | Couleurs codées dans la page |
| Légende des deux dimensions : quantité de déchets et état des routes | Actif / Inactif et catégories |
| Données de l'API (fonctionnalité 24) | Tableau JavaScript local |
| Premier livrable IMP : modification de la spécification OpenAPI | Non rédigée |

---

## 5. Code et Pull Request

- **Pull Request :** <https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/335>
- **Branche :** `Djoanddjo:feat/obj2/fe-map`, vers `main`.
- **Fichiers :** `frontend/dashboard/prototype/CARD.html` et `frontend/dashboard/prototype/README.md`.

---

## 6. Informations pour le rôle DOC

| Élément | Contenu |
|---|---|
| But | Permettre de visualiser, rechercher et filtrer des points sur une carte |
| Flux | Données locales, filtrage dans `filtered()`, affichage par `render()` |
| Champs d'un point | `id`, `name`, `category`, `status`, `lat`, `lng`, `address`, `description` |
| Catégories | `administration`, `education`, `sante`, `commerce` |
| États | `active`, `inactive` |
| Fonctions | `markerIcon()`, `filtered()`, `showDetails()`, `render()` |
| API, base de données, variables d'environnement | N/A dans le prototype |
| Dépendances externes | Leaflet 1.9.4 (unpkg), tuiles OpenStreetMap |

---

## Annexe — Aperçu de l'interface

L'interface (`CARD.html`) affiche :

- un bandeau de compteurs : 6 points affichés, 4 actifs, 2 inactifs ;
- une barre de recherche par nom, un filtre par catégorie, un filtre par état et le bouton **Réinitialiser** ;
- la carte Leaflet avec 6 marqueurs (lettres A, É, S, C ; vert = actif, rouge = inactif) ;
- la liste des points (Mairie centrale, Université de Yaoundé I, Hôpital central, Marché central…) et le panneau « Détails du point » avec la légende.

> Lors du test, le fond de carte était gris car les tuiles OpenStreetMap n'ont pas pu être chargées dans l'environnement automatisé.
