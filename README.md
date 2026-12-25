# Dossier patient hospitalier — PostgreSQL + MongoDB

Projet bases de données : un hôpital gère des données administratives
strictes (PostgreSQL) et un dossier médical au contenu variable selon
le service (MongoDB), réunis par une même application **Flask** et
déployés avec **Docker Compose**.

**Objectif** : reconstituer rapidement l'historique médical complet
d'un patient tout en garantissant la cohérence des données
administratives.

## Pourquoi deux bases ?

| | PostgreSQL | MongoDB |
|---|---|---|
| Données | patients, médecins, services, rendez-vous, facturation, comptes, journal de synchronisation | dossiers médicaux, consultations, comptes rendus, examens, prescriptions |
| Pourquoi | intégrité référentielle (clés étrangères), contraintes CHECK/UNIQUE, transactions ACID, anti-chevauchement des rendez-vous, jointures planning/facturation | structure variable selon le service (constantes, examens, valeurs libres), lecture de l'historique complet d'un patient en une requête indexée, agrégations diagnostiques/traitement |
| Requêtes servies | planning d'un médecin, factures impayées, historique administratif | historique médical, diagnostics fréquents par service, patients sous un traitement |

Une seule base ne suffirait pas : en tout-relationnel, les examens et
constantes propres à chaque service imposeraient soit des dizaines de
tables creuses, soit des colonnes JSON non contrôlées ; en
tout-document, la facturation et les rendez-vous perdraient les
garanties transactionnelles et référentielles (double réservation,
facture orpheline, paiement incohérent).

**Clé commune** : `patient_id`, UUID généré par PostgreSQL, recopié
tel quel (chaîne) dans chaque document MongoDB. Le numéro lisible
`numero_dossier` (`PAT-2026-0001`) est aussi dénormalisé dans Mongo
pour l'affichage.

**Cohérence** : création d'un patient = transaction SQL (patient +
événement dans la table d'outbox `evenements_sync`), puis création du
dossier MongoDB (upsert idempotent). Si Mongo est en panne,
l'événement reste `echec`, visible au tableau de bord, et rejouable
(`POST /sync/rejouer`, bouton admin). `scripts/check_coherence.py`
vérifie qu'il n'existe ni patient sans dossier, ni document orphelin.

**Confidentialité** : rôles applicatifs Flask (`admin`, `medecin`,
`secretaire`, `facturation`) + rôles PostgreSQL (`db/postgres/02_roles.sql`,
GRANT au moindre privilège, exemple RLS) + rôles MongoDB
(`db/mongo/03_roles.js` : aucun compte Mongo pour secrétariat et
facturation). Validation `$jsonSchema` stricte sur les collections
médicales.

## Lancement (Docker Compose)

```powershell
cd dossier-patient-hospitalier
docker compose up --build -d
docker compose exec app python scripts/init_db.py
docker compose exec app python scripts/seed.py --reset
docker compose exec app python scripts/check_coherence.py
```

Puis ouvrir http://localhost:5000

Succès attendu : `check_coherence.py` affiche `COHÉRENT`, le tableau
de bord montre 500 patients, 40 médecins et les consultations Mongo.

Comptes de démonstration : `admin/admin123`, `medecin/medecin123`,
`secretaire/secretaire123`, `facturation/facturation123`
(à changer hors démonstration).

Volumes générés par défaut : 8 services, 40 médecins, 500 patients,
3 000 rendez-vous, ~2 200 consultations, factures des rendez-vous
terminés. Modifiables : `python scripts/seed.py --patients 2000 --rdv 12000 --reset`.

## Sans Docker

PostgreSQL 16 et MongoDB 7 locaux, puis :

```powershell
pip install -r requirements.txt
$env:DATABASE_URL="postgresql://hopital:hopital_demo@localhost:5432/hopital"
$env:MONGO_URI="mongodb://localhost:27017/hopital"
python scripts/init_db.py
python scripts/seed.py --reset
python app/app.py
```

## Structure

```
app/app.py                  application Flask (auth, rôles, pages, API)
app/templates/              interface HTML
db/postgres/01_schema.sql   schéma relationnel normalisé + contraintes
db/postgres/02_roles.sql    rôles et droits PostgreSQL
db/postgres/03_queries.sql  requêtes SQL (planning, impayées...)
db/mongo/01_validation.js   validation $jsonSchema + index
db/mongo/02_aggregations.js agrégations (diagnostics, traitement...)
db/mongo/03_roles.js        rôles et utilisateurs MongoDB
scripts/init_db.py          initialisation des deux bases
scripts/seed.py             génération de données réalistes
scripts/check_coherence.py  contrôle de cohérence inter-bases
scripts/benchmark.py        mesures de temps des requêtes clés
tests/test_projet.py        tests unitaires (+ intégration optionnelle)
rapport/                    rapport du projet (DOCX, PDF, Markdown)
docker-compose.yml          PostgreSQL + MongoDB + Flask
```

## Routes et rôles (Flask)

| Route | Méthodes | Rôles autorisés | Rôle fonctionnel |
|---|---|---|---|
| `/login` | GET, POST | Public | Connexion |
| `/logout` | GET | Connecté | Déconnexion |
| `/` | GET | Tous les rôles | Tableau de bord |
| `/patients` | GET | `admin`, `medecin`, `secretaire` | Recherche et liste des patients |
| `/patients/nouveau` | GET, POST | `admin`, `secretaire` | Création patient (PostgreSQL + outbox + MongoDB) |
| `/patients/<patient_id>` | GET | `admin`, `medecin`, `secretaire` | Fiche patient (médical réservé à `admin`/`medecin`) |
| `/patients/<patient_id>/consultations` | POST | `admin`, `medecin` | Ajout d'une consultation (MongoDB) |
| `/api/patients/<patient_id>/historique` | GET | `admin`, `medecin` | API JSON de l'historique complet |
| `/planning` | GET | `admin`, `medecin`, `secretaire` | Planning quotidien d'un médecin |
| `/rendez-vous/nouveau` | GET, POST | `admin`, `secretaire` | Création d'un rendez-vous (PostgreSQL uniquement, anti-chevauchement) |
| `/factures` | GET | `admin`, `facturation` | Suivi des factures impayées |
| `/statistiques` | GET | `admin`, `medecin` | Statistiques et diagnostics MongoDB |
| `/sync/rejouer` | POST | `admin` | Rejeu des événements d'outbox vers MongoDB |
| `/api/health` | GET | Public | Santé PostgreSQL / MongoDB |

## Mesures et vérifications

```powershell
docker compose exec app python scripts/benchmark.py
python -m pytest tests -q
```

Le rapport (`rapport/`) présente les modèles, les requêtes, les
mesures obtenues, la confidentialité et les limites.
