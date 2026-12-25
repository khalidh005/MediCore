# Compte Rendu de Projet — Dossier Patient Hospitalier (MediCore)

**Architecture bi-bases PostgreSQL 16 + MongoDB 7, Application Flask & Docker Compose**

- **Auteur :** Khalid Hida — Master Data & IA, INPT Rabat
- **Projet :** MediCore — Système de gestion du dossier patient hospitalier
- **Date :** Décembre 2026

---

## Table des matières

1. [Présentation du projet et problématique](#1-présentation-du-projet-et-problématique)
2. [Justification de l'architecture bi-bases (SQL + NoSQL)](#2-justification-de-larchitecture-bi-bases-sql--nosql)
3. [Architecture technique et déploiement Docker Compose](#3-architecture-technique-et-déploiement-docker-compose)
4. [Modèle relationnel PostgreSQL et diagramme ER](#4-modèle-relationnel-postgresql-et-diagramme-er)
5. [Modèle documentaire MongoDB et validation `$jsonSchema`](#5-modèle-documentaire-mongodb-et-validation-jsonschema)
6. [Attributs communs, cohérence inter-bases et gestion des pannes](#6-attributs-communs-cohérence-inter-bases-et-gestion-des-pannes)
7. [Requêtes SQL et pipelines d'agrégation MongoDB](#7-requêtes-sql-et-pipelines-dagrégation-mongodb)
8. [Application web Flask (MediCore) : routes et interfaces](#8-application-web-flask-medicore--routes-et-interfaces)
9. [Confidentialité et contrôle d'accès à trois niveaux](#9-confidentialité-et-contrôle-daccès-à-trois-niveaux)
10. [Génération du jeu de données réaliste (`seed.py`)](#10-génération-du-jeu-de-données-réaliste-seedpy)
11. [Mesures de performance, tests et vérifications](#11-mesures-de-performance-tests-et-vérifications)
12. [Limites, bilan et perspectives](#12-limites-bilan-et-perspectives)

---

## 1. Présentation du projet et problématique

Un établissement hospitalier manipule au quotidien deux catégories d'informations aux contraintes structurelles opposées :

1. **Les données administratives et financières** : identité des patients, annuaire des médecins et services, planification des rendez-vous, facturation détaillée et encaissements. Ces données exigent une intégrité référentielle stricte, des transactions ACID et des contraintes métier fortes (par exemple, interdire qu'un médecin ait deux rendez-vous actifs au même moment, ou qu'une facture existe sans patient).
2. **Les données médicales cliniques** : dossier médical de fond (allergies, antécédents, traitements chroniques) et comptes rendus de consultations. Ces données sont **polymorphes selon la spécialité** : une consultation de cardiologie enregistre une tension artérielle, une fréquence cardiaque et un ECG ; une consultation d'ophtalmologie relève une acuité visuelle et une pression intraoculaire ; une consultation de pédiatrie mesure le poids, la taille et la température.

**Objectif du projet MediCore :** concevoir et déployer une application hospitalière unifiée permettant de **reconstituer instantanément l'historique médical et administratif complet d'un patient**, tout en garantissant la cohérence inter-bases, la confidentialité selon le rôle de l'utilisateur et la reproductibilité complète via Docker Compose.

---

## 2. Justification de l'architecture bi-bases (SQL + NoSQL)

Le projet associe **PostgreSQL 16** (base relationnelle SQL) et **MongoDB 7** (base documentaire NoSQL) derrière une unique application **Python Flask**.

| Critère | PostgreSQL 16 (SQL) | MongoDB 7 (NoSQL documentaire) |
|---|---|---|
| **Données portées** | `services`, `medecins`, `patients`, `rendez_vous`, `factures`, `lignes_facture`, `paiements`, `utilisateurs`, `evenements_sync` | `dossiers_medicaux`, `consultations` (avec `constantes`, `examens[]` et `prescriptions[]` embarqués) |
| **Garanties clés** | Clés étrangères, `CHECK`/`UNIQUE`, transactions ACID, contrainte d'exclusion GiST (`tstzrange`) | Schéma flexible par service, validation `$jsonSchema`, lecture complète sans jointure |
| **Requêtes servies** | Planning quotidien d'un médecin, factures impayées (`v_factures_solde`), recherche patient, prise de RDV | Historique médical complet d'un patient, Top 5 diagnostics CIM-10 par service, recherche de patients sous traitement |

### Pourquoi une seule base ne suffirait pas ?

- **Limites du tout-relationnel :** modéliser des constantes et examens différents pour 8 services médicaux obligerait soit à multiplier des tables spécialisées ou un modèle EAV (Entity-Attribute-Value) très coûteux en jointures pour reconstruire une fiche patient, soit à stocker des colonnes `JSONB` non normalisées perdant le contrôle structurel sur les champs obligatoires.
- **Limites du tout-document :** gérer les rendez-vous et la facturation dans MongoDB ferait perdre les clés étrangères natives, les vues calculées relationnelles et surtout la contrainte d'exclusion temporelle (`EXCLUDE USING gist`) qui empêche nativement toute double réservation d'un médecin au niveau du moteur de base de données.

---

## 3. Architecture technique et déploiement Docker Compose

L'ensemble de la pile est orchestré par `docker-compose.yml` avec trois services isolés sur un réseau Docker interne :

```mermaid
flowchart LR
    U["Navigateur Web<br/>(Admin, Médecin, Secrétaire, Facturation)"] -->|"HTTP :5000"| F["Application Flask<br/>(app/app.py + Templates)"]
    F -->|"psycopg2 :5432<br/>Administratif & Outbox"| PG[("PostgreSQL 16<br/>pg_data")]
    F -->|"pymongo :27017<br/>Dossiers & Consultations"| MG[("MongoDB 7<br/>mongo_data")]
```

| Service | Image / Build | Port exposé | Volume persistant | Rôle & Healthcheck |
|---|---|---|---|---|
| `postgres` | `postgres:16-alpine` | `5432:5432` | `pg_data` | Base relationnelle ; initialise `01_schema.sql` et `02_roles.sql` ; `pg_isready` |
| `mongo` | `mongo:7` | `27017:27017` | `mongo_data` | Base documentaire avec `--auth` ; `db.adminCommand('ping')` |
| `app` | `Dockerfile` (`python:3.12-slim`) | `5000:5000` | — | Serveur Flask ; ne démarre qu'après `service_healthy` des deux bases |

---

## 4. Modèle relationnel PostgreSQL et diagramme ER

Le schéma relationnel (`db/postgres/01_schema.sql`) est normalisé en **troisième forme normale (3NF)**. Aucun total calculable n'est stocké en double : la vue `v_factures_solde` calcule dynamiquement le total des lignes, le total payé et le reste à payer.

```mermaid
erDiagram
    SERVICES ||--o{ MEDECINS : "rattache"
    SERVICES ||--o{ RENDEZ_VOUS : "accueille"
    MEDECINS ||--o{ RENDEZ_VOUS : "assure"
    MEDECINS |o--o{ UTILISATEURS : "compte lie"
    PATIENTS ||--o{ RENDEZ_VOUS : "prend"
    PATIENTS ||--o{ FACTURES : "recoit"
    PATIENTS ||--o{ EVENEMENTS_SYNC : "declenche"
    RENDEZ_VOUS |o--o| FACTURES : "genere"
    FACTURES ||--o{ LIGNES_FACTURE : "contient"
    FACTURES ||--o{ PAIEMENTS : "regle"

    PATIENTS {
        uuid patient_id PK
        varchar numero_dossier UK
        varchar cin UK
        varchar nom
        varchar prenom
        date date_naissance
        char sexe
        varchar groupe_sanguin
    }
    MEDECINS {
        serial medecin_id PK
        varchar matricule UK
        varchar nom
        varchar prenom
        varchar specialite
        int service_id FK
        boolean actif
    }
    RENDEZ_VOUS {
        bigserial rdv_id PK
        uuid patient_id FK
        int medecin_id FK
        int service_id FK
        timestamptz debut
        timestamptz fin
        varchar motif
        varchar statut
    }
```

### Contrainte clé : anti-chevauchement GiST sur `rendez_vous`

Grâce à l'extension `btree_gist`, PostgreSQL garantit au niveau moteur qu'un médecin ne peut jamais avoir deux rendez-vous actifs (`planifie` ou `confirme`) sur des plages horaires qui se recoupent :

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

EXCLUDE USING gist (
    medecin_id WITH =,
    tstzrange(debut, fin) WITH &&
) WHERE (statut IN ('planifie','confirme'))
```

Lorsqu'un utilisateur tente d'insérer un créneau chevauchant, PostgreSQL lève une exception `ExclusionViolation` (code SQLSTATE `23P01`), interceptée proprement par Flask pour afficher un message clair en français.

---

## 5. Modèle documentaire MongoDB et validation `$jsonSchema`

MongoDB stocke deux collections protégées par des validateurs `$jsonSchema` en mode `validationLevel: "strict"` et `validationAction: "error"` (`db/mongo/01_validation.js` / `scripts/mongo_schema.py`) :

1. **`dossiers_medicaux`** (1 document par patient, index unique sur `patient_id`) : contient `patient_id`, `numero_dossier`, `groupe_sanguin`, `allergies[]`, `antecedents[]` (`libelle`, `depuis`), `traitements_chroniques[]`, `cree_le`, `maj_le`.
2. **`consultations`** (1 document par consultation, index composé `{patient_id: 1, date: -1}`) : contient le noyau commun validé (`patient_id`, `numero_dossier`, `medecin_id`, `service_code`, `rdv_id`, `date`, `diagnostic` avec code CIM-10 `^[A-Z][0-9]{2}(\.[0-9])?$`) et des **sous-documents embarqués** (`constantes` libres par service, `examens[]`, `prescriptions[]`).

```json
{
  "patient_id": "123e4567-e89b-12d3-a456-426614174000",
  "numero_dossier": "PAT-2026-0042",
  "medecin_id": 7,
  "service_code": "CARDIO",
  "rdv_id": 1234,
  "date": "2026-11-03T09:30:00Z",
  "diagnostic": {
    "code_cim10": "I10",
    "libelle": "Hypertension artérielle essentielle",
    "severite": "moderee"
  },
  "constantes": { "tension_sys": 142, "tension_dia": 91, "frequence_cardiaque": 78 },
  "examens": [{ "type": "ECG", "resultat": "Normal", "valeurs": {} }],
  "prescriptions": [{ "medicament": "Amlodipine", "dosage": "5 mg", "posologie": "1 fois par jour", "duree_jours": 90 }]
}
```

---

## 6. Attributs communs, cohérence inter-bases et gestion des pannes

### Attributs communs reliant PostgreSQL et MongoDB

| Attribut | Type PostgreSQL | Type MongoDB | Rôle dans le couplage inter-bases |
|---|---|---|---|
| **`patient_id`** | `UUID` (`PK` de `patients`) | `string` (regex UUID v4) | **Clé pivot commune** reliant toutes les données administratives et médicales d'un patient |
| `numero_dossier` | `VARCHAR(20)` (`UNIQUE`) | `string` (`PAT-YYYY-NNNN`) | Identifiant métier lisible dénormalisé pour l'affichage et les agrégations |
| `medecin_id` | `INTEGER` (`PK` de `medecins`) | `int` | Référence du praticien ayant réalisé la consultation |
| `service_code` | `VARCHAR(20)` (`services.code`) | `string` (enum des 8 services) | Code du service médical pour les statistiques par spécialité |
| `rdv_id` | `BIGINT` (`PK` de `rendez_vous`) | `int` (optionnel) | Lien entre le rendez-vous administratif et la consultation clinique |

### Cohérence par Outbox transactionnelle (`evenements_sync`)

En l'absence de transaction distribuée (2PC) entre PostgreSQL et MongoDB, la création d'un patient suit le patron **Outbox transactionnelle** :

```mermaid
sequenceDiagram
    participant App as Flask (/patients/nouveau)
    participant PG as PostgreSQL
    participant MG as MongoDB
    App->>PG: BEGIN : INSERT patients + INSERT evenements_sync ('en_attente')
    PG-->>App: COMMIT (patient_id)
    App->>MG: update_one(patient_id, $setOnInsert, upsert=True)
    alt MongoDB disponible
        MG-->>App: OK (idempotent)
        App->>PG: UPDATE evenements_sync SET statut='termine'
    else MongoDB indisponible
        MG--xApp: Exception
        App->>PG: UPDATE evenements_sync SET statut='echec', derniere_erreur=...
        Note over App,PG: Visible au tableau de bord ; rejouable via POST /sync/rejouer
    end
```

- **Aucune donnée orpheline :** l'ajout d'une consultation vérifie d'abord l'existence du `patient_id` dans PostgreSQL.
- **Contrôle automatisé :** `scripts/check_coherence.py` vérifie à tout moment l'absence de patient sans dossier, de dossier/consultation orphelin et d'événement non terminé (`COHÉRENT`).
- **Opérations purement administratives :** la création d'un rendez-vous (`POST /rendez-vous/nouveau`) écrit exclusivement dans PostgreSQL (`rendez_vous`) sans toucher MongoDB.

---

## 7. Requêtes SQL et pipelines d'agrégation MongoDB

- **SQL (`db/postgres/03_queries.sql`) :**
  1. Planning quotidien d'un médecin (`JOIN patients`, `JOIN services`, filtre sur plage horaire `[jour, jour + 1 day)`).
  2. Factures impayées via la vue `v_factures_solde` avec calcul du retard `GREATEST(CURRENT_DATE - date_echeance, 0)`.
  3. Historique administratif d'un patient, charge des médecins sur 30 jours, recettes mensuelles par mode de paiement.
- **MongoDB (`db/mongo/02_aggregations.js`) :**
  1. **Top 5 diagnostics CIM-10 par service :** `$group` par `(service_code, code_cim10, libelle)`, `$sort`, second `$group` par service avec `$push` puis `$slice: 5`.
  2. **Patients sous traitement donné (ex. Metformine) :** `$match` indexé sur `prescriptions.medicament`, `$unwind`, second `$match`, `$sort` par date décroissante, `$group` par patient (`$first`, `$sum`).

---

## 8. Application web Flask (MediCore) : routes et interfaces

L'interface front-end **MediCore** suit un design clinique unifié (sidebar fixe, barre de recherche globale, cartes arrondies, graphiques SVG interactifs et tableaux responsives).

| Route | Méthodes | Rôles autorisés | Description |
|---|---|---|---|
| `/login` | GET, POST | Public | Authentification par mot de passe haché Werkzeug |
| `/logout` | GET | Connecté | Fermeture de session |
| `/` | GET | Tous les rôles | Tableau de bord (KPIs, graphiques, alertes sync) |
| `/patients` | GET | `admin`, `medecin`, `secretaire` | Recherche multi-critères (nom, prénom, dossier, CIN) |
| `/patients/nouveau` | GET, POST | `admin`, `secretaire` | Création patient (PostgreSQL + Outbox + MongoDB) |
| `/patients/<patient_id>` | GET | `admin`, `medecin`, `secretaire` | Fiche patient unifiée (section médicale masquée au secrétariat) |
| `/patients/<patient_id>/consultations` | POST | `admin`, `medecin` | Ajout d'une consultation validée par `$jsonSchema` |
| `/api/patients/<patient_id>/historique` | GET | `admin`, `medecin` | API JSON de reconstitution complète |
| `/planning` | GET | `admin`, `medecin`, `secretaire` | Planning quotidien d'un médecin |
| `/rendez-vous/nouveau` | GET, POST | `admin`, `secretaire` | **Prise de rendez-vous** (PostgreSQL uniquement, `service_id` auto, anti-chevauchement) |
| `/factures` | GET | `admin`, `facturation` | Suivi des factures impayées et graphique de répartition |
| `/statistiques` | GET | `admin`, `medecin` | Agrégations MongoDB (Top 5 CIM-10 et recherche médicament) |
| `/sync/rejouer` | POST | `admin` | Rejeu manuel des événements d'outbox |
| `/api/health` | GET | Public | Sonde de disponibilité PostgreSQL & MongoDB |

---

## 9. Confidentialité et contrôle d'accès à trois niveaux

1. **Niveau applicatif Flask :** décorateur `@login_required(*roles)` retournant `403` en cas de rôle insuffisant.

| Rôle | Patients | Nouveau patient | Dossier médical | Planning | Nouveau RDV | Factures | Statistiques |
|---|---|---|---|---|---|---|---|
| `admin` | oui | oui | oui | oui | oui | oui | oui |
| `medecin` | oui | non (`403`) | oui | oui | non (`403`) | non (`403`) | oui |
| `secretaire` | oui (admin seul) | oui | non | oui | oui | non (`403`) | non (`403`) |
| `facturation` | non (`403`) | non (`403`) | non (`403`) | non (`403`) | non (`403`) | oui | non (`403`) |

2. **Niveau PostgreSQL (`db/postgres/02_roles.sql`) :** rôles `role_medecin`, `role_secretaire`, `role_facturation`, `role_lecture` selon le principe du moindre privilège (ex. `role_facturation` ne lit que `patient_id, numero_dossier, nom, prenom` ; exemple de Row-Level Security fourni).
3. **Niveau MongoDB (`db/mongo/03_roles.js`) :** rôles `role_medecin` (lecture/écriture sans suppression) et `role_lecture_medicale` ; aucun compte MongoDB pour le secrétariat et la facturation.

---

## 10. Génération du jeu de données réaliste (`seed.py`)

`scripts/seed.py` génère un jeu déterministe (graine fixe) représentatif d'un hôpital :
- **8 services** (`CARDIO`, `PEDIA`, `OPHTA`, `NEURO`, `ORTHO`, `URG`, `DERM`, `ENDO`), **40 médecins** (5 par service), **500 patients**.
- **3 000 rendez-vous** répartis sur les médecins sans aucun chevauchement.
- **~2 200 consultations MongoDB** rattachées aux rendez-vous terminés, avec constantes et examens propres à chaque service.
- **Factures, lignes de facture et paiements** (états `payee`, `partielle`, `impayee`).

---

## 11. Mesures de performance, tests et vérifications

### Mesures réelles (`scripts/benchmark.py`, 20 exécutions sur Docker)

| Requête | Moyenne | Min / Max | Volume retourné |
|---|---|---|---|
| SQL — Planning d'un médecin (1 jour) | **0,95 ms** | 0,55 / 1,76 ms | 5 lignes |
| SQL — Factures impayées (`v_factures_solde`) | **10,90 ms** | 6,51 / 15,83 ms | 880 lignes |
| SQL — Historique RDV d'un patient | **0,70 ms** | 0,39 / 1,17 ms | 7 lignes |
| MongoDB — Historique consultations d'un patient | **1,47 ms** | 0,90 / 2,19 ms | 6 documents |
| MongoDB — Diagnostics fréquents par service | **7,02 ms** | 4,35 / 9,91 ms | 32 groupes |
| MongoDB — Patients sous Metformine | **4,53 ms** | 3,38 / 6,84 ms | 164 documents |

### Contrôle de cohérence et tests

- `scripts/check_coherence.py` sur la base Docker active : **500 patients PostgreSQL, 500 dossiers MongoDB, 0 sans dossier, 0 orphelin, 0 événement en attente → `COHÉRENT`**.
- `pytest tests -q` : **4 tests unitaires réussis** (cohérence des services, format CIM-10, validateurs `$jsonSchema`, constantes par service) ; 1 test d'intégration activable via `TEST_INTEGRATION=1`.

---

## 12. Limites, bilan et perspectives

- **Absence de transaction distribuée (2PC) :** l'outbox transactionnelle garantit l'absence d'incohérence silencieuse, mais un rejeu automatique périodique (worker ou cron) compléterait le rejeu manuel admin.
- **Dénormalisation maîtrisée :** `numero_dossier` et `service_code` sont recopiés dans MongoDB ; une modification côté SQL nécessiterait une propagation asynchrone.
- **Sécurité de production :** remplacer les comptes de démonstration par des comptes nominatifs, activer HTTPS, configurer un gestionnaire de secrets et activer la RLS PostgreSQL par session.
- **Évolutions fonctionnelles :** impression d'ordonnances PDF, annulation/modification de rendez-vous, et portail patient externe.
