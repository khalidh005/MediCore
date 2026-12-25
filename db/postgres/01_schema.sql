-- ============================================================
-- Dossier patient hospitalier — schéma relationnel (PostgreSQL)
-- Données administratives strictes : intégrité référentielle,
-- contraintes CHECK/UNIQUE, anti-chevauchement des rendez-vous.
-- Clé commune avec MongoDB : patients.patient_id (UUID),
-- recopiée telle quelle (chaîne) dans chaque document médical.
-- ============================================================
-- gen_random_uuid() est natif depuis PostgreSQL 13.
CREATE EXTENSION IF NOT EXISTS btree_gist;  -- exclusion temporelle

CREATE TABLE IF NOT EXISTS services (
    service_id   SERIAL PRIMARY KEY,
    code         VARCHAR(20)  NOT NULL UNIQUE,          -- CARDIO, PEDIA...
    nom          VARCHAR(100) NOT NULL UNIQUE,
    batiment     VARCHAR(50),
    telephone    VARCHAR(20)
);

CREATE TABLE IF NOT EXISTS medecins (
    medecin_id   SERIAL PRIMARY KEY,
    matricule    VARCHAR(20)  NOT NULL UNIQUE,
    nom          VARCHAR(80)  NOT NULL,
    prenom       VARCHAR(80)  NOT NULL,
    specialite   VARCHAR(80)  NOT NULL,
    email        VARCHAR(120) NOT NULL UNIQUE
                 CHECK (email LIKE '%@%.%'),
    telephone    VARCHAR(20),
    service_id   INTEGER NOT NULL REFERENCES services(service_id)
                 ON UPDATE CASCADE ON DELETE RESTRICT,
    actif        BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS patients (
    patient_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),  -- clé commune
    numero_dossier VARCHAR(20) NOT NULL UNIQUE,                 -- PAT-2026-0001
    cin            VARCHAR(20) NOT NULL UNIQUE,
    nom            VARCHAR(80) NOT NULL,
    prenom         VARCHAR(80) NOT NULL,
    date_naissance DATE NOT NULL CHECK (date_naissance <= CURRENT_DATE),
    sexe           CHAR(1) NOT NULL CHECK (sexe IN ('M','F')),
    telephone      VARCHAR(20),
    email          VARCHAR(120) CHECK (email IS NULL OR email LIKE '%@%.%'),
    adresse        TEXT,
    groupe_sanguin VARCHAR(5)
                   CHECK (groupe_sanguin IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    cree_le        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rendez_vous (
    rdv_id     BIGSERIAL PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES patients(patient_id) ON DELETE RESTRICT,
    medecin_id INTEGER NOT NULL REFERENCES medecins(medecin_id) ON DELETE RESTRICT,
    service_id INTEGER NOT NULL REFERENCES services(service_id) ON DELETE RESTRICT,
    debut      TIMESTAMPTZ NOT NULL,
    fin        TIMESTAMPTZ NOT NULL,
    motif      VARCHAR(200) NOT NULL,
    statut     VARCHAR(20) NOT NULL DEFAULT 'planifie'
               CHECK (statut IN ('planifie','confirme','termine','annule','absent')),
    CHECK (fin > debut),
    -- Un médecin ne peut pas avoir deux rendez-vous actifs qui se chevauchent.
    EXCLUDE USING gist (
        medecin_id WITH =,
        tstzrange(debut, fin) WITH &&
    ) WHERE (statut IN ('planifie','confirme'))
);

CREATE TABLE IF NOT EXISTS factures (
    facture_id   BIGSERIAL PRIMARY KEY,
    numero       VARCHAR(20) NOT NULL UNIQUE,           -- FAC-2026-00001
    patient_id   UUID NOT NULL REFERENCES patients(patient_id) ON DELETE RESTRICT,
    rdv_id       BIGINT REFERENCES rendez_vous(rdv_id) ON DELETE SET NULL,
    date_emission DATE NOT NULL DEFAULT CURRENT_DATE,
    date_echeance DATE NOT NULL,
    statut       VARCHAR(20) NOT NULL DEFAULT 'impayee'
                 CHECK (statut IN ('impayee','partielle','payee','annulee')),
    CHECK (date_echeance >= date_emission)
);

CREATE TABLE IF NOT EXISTS lignes_facture (
    ligne_id    BIGSERIAL PRIMARY KEY,
    facture_id  BIGINT NOT NULL REFERENCES factures(facture_id) ON DELETE CASCADE,
    libelle     VARCHAR(150) NOT NULL,
    quantite    INTEGER NOT NULL DEFAULT 1 CHECK (quantite > 0),
    prix_unitaire NUMERIC(10,2) NOT NULL CHECK (prix_unitaire >= 0),
    UNIQUE (facture_id, libelle)
);

CREATE TABLE IF NOT EXISTS paiements (
    paiement_id BIGSERIAL PRIMARY KEY,
    facture_id  BIGINT NOT NULL REFERENCES factures(facture_id) ON DELETE RESTRICT,
    montant     NUMERIC(10,2) NOT NULL CHECK (montant > 0),
    mode        VARCHAR(20) NOT NULL
                CHECK (mode IN ('especes','carte','virement','assurance')),
    paye_le     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Comptes de l'application Flask (mot de passe haché Werkzeug).
CREATE TABLE IF NOT EXISTS utilisateurs (
    utilisateur_id SERIAL PRIMARY KEY,
    login        VARCHAR(50) NOT NULL UNIQUE,
    mot_de_passe_hash TEXT NOT NULL,
    role         VARCHAR(20) NOT NULL
                 CHECK (role IN ('admin','medecin','secretaire','facturation')),
    medecin_id   INTEGER REFERENCES medecins(medecin_id) ON DELETE SET NULL,
    actif        BOOLEAN NOT NULL DEFAULT TRUE
);

-- Outbox transactionnelle : chaque écriture qui doit aussi exister
-- dans MongoDB est journalisée ici DANS la même transaction SQL.
-- Un échec Mongo laisse une ligne 'en_attente'/'echec' rejouable,
-- jamais une incohérence silencieuse.
CREATE TABLE IF NOT EXISTS evenements_sync (
    evenement_id BIGSERIAL PRIMARY KEY,
    type_evenement VARCHAR(40) NOT NULL,        -- creation_dossier...
    patient_id   UUID NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    payload      JSONB NOT NULL DEFAULT '{}'::jsonb,
    statut       VARCHAR(20) NOT NULL DEFAULT 'en_attente'
                 CHECK (statut IN ('en_attente','termine','echec')),
    tentatives   INTEGER NOT NULL DEFAULT 0,
    derniere_erreur TEXT,
    cree_le      TIMESTAMPTZ NOT NULL DEFAULT now(),
    traite_le    TIMESTAMPTZ
);

-- Index des requêtes fréquentes
CREATE INDEX IF NOT EXISTS idx_rdv_medecin_debut ON rendez_vous(medecin_id, debut);
CREATE INDEX IF NOT EXISTS idx_rdv_patient_debut ON rendez_vous(patient_id, debut DESC);
CREATE INDEX IF NOT EXISTS idx_factures_statut_echeance ON factures(statut, date_echeance);
CREATE INDEX IF NOT EXISTS idx_factures_patient ON factures(patient_id);
CREATE INDEX IF NOT EXISTS idx_patients_nom ON patients(lower(nom), lower(prenom));
CREATE INDEX IF NOT EXISTS idx_sync_statut ON evenements_sync(statut, cree_le);

-- Vue : solde restant par facture (total des lignes - paiements)
CREATE OR REPLACE VIEW v_factures_solde AS
SELECT f.facture_id, f.numero, f.patient_id, f.date_emission,
       f.date_echeance, f.statut,
       COALESCE(l.total, 0) AS total,
       COALESCE(p.total_paye, 0) AS total_paye,
       COALESCE(l.total, 0) - COALESCE(p.total_paye, 0) AS reste_a_payer
FROM factures f
LEFT JOIN (SELECT facture_id, SUM(quantite * prix_unitaire) AS total
           FROM lignes_facture GROUP BY facture_id) l
       ON l.facture_id = f.facture_id
LEFT JOIN (SELECT facture_id, SUM(montant) AS total_paye
           FROM paiements GROUP BY facture_id) p
       ON p.facture_id = f.facture_id;
