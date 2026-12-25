"""Contrôle de cohérence entre PostgreSQL et MongoDB.

Vérifie : (1) chaque patient SQL a un dossier Mongo,
(2) aucun dossier/consultation Mongo orphelin (patient_id inconnu),
(3) aucun événement d'outbox en attente/en échec.
Code de sortie 0 si tout est cohérent, 1 sinon.
Usage : python scripts/check_coherence.py
"""
import os
import sys

import psycopg2
from pymongo import MongoClient

PG_DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://hopital:hopital_demo@localhost:5432/hopital")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/hopital")
MONGO_DB = os.environ.get("MONGO_DB", "hopital")


def main():
    with psycopg2.connect(PG_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT patient_id::text FROM patients")
        patients_sql = {r[0] for r in cur.fetchall()}
        cur.execute("""SELECT COUNT(*) FROM evenements_sync
                       WHERE statut <> 'termine'""")
        sync_en_attente = cur.fetchone()[0]
    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)[MONGO_DB]
    dossiers = set(mongo.dossiers_medicaux.distinct("patient_id"))
    consultations = set(mongo.consultations.distinct("patient_id"))

    sans_dossier = patients_sql - dossiers
    dossiers_orphelins = dossiers - patients_sql
    consultations_orphelines = consultations - patients_sql
    print(f"Patients PostgreSQL        : {len(patients_sql)}")
    print(f"Dossiers MongoDB           : {len(dossiers)}")
    print(f"Patients sans dossier      : {len(sans_dossier)}")
    print(f"Dossiers orphelins         : {len(dossiers_orphelins)}")
    print(f"Consultations orphelines   : {len(consultations_orphelines)}")
    print(f"Événements sync non terminés : {sync_en_attente}")
    coherent = not (sans_dossier or dossiers_orphelins
                    or consultations_orphelines or sync_en_attente)
    print("COHÉRENT" if coherent else "INCOHÉRENCES DÉTECTÉES")
    sys.exit(0 if coherent else 1)


if __name__ == "__main__":
    main()
