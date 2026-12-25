-- ============================================================
-- Confidentialité côté PostgreSQL : rôles de groupe + GRANT.
-- Principe du moindre privilège : chaque métier ne voit que
-- les tables dont il a besoin. Les mots de passe ci-dessous
-- sont des exemples de DÉMONSTRATION, à changer en production
-- (variables d'environnement / coffre de secrets).
-- À exécuter par le superutilisateur après 01_schema.sql.
-- ============================================================

DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='role_medecin') THEN
    CREATE ROLE role_medecin NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='role_secretaire') THEN
    CREATE ROLE role_secretaire NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='role_facturation') THEN
    CREATE ROLE role_facturation NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='role_lecture') THEN
    CREATE ROLE role_lecture NOLOGIN; END IF;
END $$;

-- Médecin : lit patients/services/médecins, gère ses rendez-vous,
-- aucun accès à la facturation ni aux comptes utilisateurs.
GRANT SELECT ON services, medecins, patients TO role_medecin;
GRANT SELECT, INSERT, UPDATE ON rendez_vous TO role_medecin;

-- Secrétaire : accueil et rendez-vous, aucune donnée financière.
GRANT SELECT, INSERT, UPDATE ON patients, rendez_vous TO role_secretaire;
GRANT SELECT ON services, medecins TO role_secretaire;

-- Facturation : factures/paiements + identité patient minimale
-- (via la vue), aucun accès aux rendez-vous détaillés.
GRANT SELECT, INSERT, UPDATE ON factures, lignes_facture, paiements
  TO role_facturation;
GRANT SELECT ON v_factures_solde TO role_facturation;
GRANT SELECT (patient_id, numero_dossier, nom, prenom) ON patients
  TO role_facturation;

-- Lecture seule (statistiques / audit).
GRANT SELECT ON services, medecins, patients, rendez_vous,
                factures, lignes_facture, paiements TO role_lecture;

-- Exemple de compte de connexion rattaché à un rôle de groupe :
-- CREATE ROLE dr_alaoui LOGIN PASSWORD 'a-changer' IN ROLE role_medecin;

-- Row-Level Security (exemple activable) : un médecin ne voit que
-- ses propres rendez-vous. L'application pose la variable de session
--   SET app.medecin_id = '12';
-- ALTER TABLE rendez_vous ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY rdv_medecin ON rendez_vous
--   USING (medecin_id = current_setting('app.medecin_id', true)::int);
