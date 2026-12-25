"""Mesures : temps moyen des requêtes clés des deux bases
(20 exécutions chacune, après 3 d'échauffement).
Usage : python scripts/benchmark.py
"""
import os
import statistics
import time

import psycopg2
from pymongo import MongoClient

PG_DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://hopital:hopital_demo@localhost:5432/hopital")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/hopital")
MONGO_DB = os.environ.get("MONGO_DB", "hopital")
N = 20


def mesurer(nom, fn):
    for _ in range(3):
        fn()
    temps = []
    for _ in range(N):
        t0 = time.perf_counter()
        resultat = fn()
        temps.append((time.perf_counter() - t0) * 1000)
    print(f"{nom:<55} {statistics.mean(temps):7.2f} ms  "
          f"(min {min(temps):.2f}, max {max(temps):.2f}, "
          f"{len(resultat)} lignes/documents)")


def main():
    conn = psycopg2.connect(PG_DSN)
    cur = conn.cursor()
    # Jour le plus chargé d'un médecin : mesure représentative.
    cur.execute("""SELECT medecin_id, debut::date FROM rendez_vous
                   GROUP BY medecin_id, debut::date
                   ORDER BY COUNT(*) DESC LIMIT 1""")
    medecin_id, jour = cur.fetchone()
    cur.execute("SELECT patient_id::text FROM patients LIMIT 1")
    patient_id = cur.fetchone()[0]
    mongo = MongoClient(MONGO_URI)[MONGO_DB]

    def planning():
        cur.execute("""SELECT r.debut, p.nom FROM rendez_vous r
                       JOIN patients p ON p.patient_id=r.patient_id
                       WHERE r.medecin_id=%s AND r.debut>=%s::date
                         AND r.debut<%s::date+INTERVAL '1 day'
                       ORDER BY r.debut""", (medecin_id, jour, jour))
        return cur.fetchall()

    def impayees():
        cur.execute("""SELECT numero, reste_a_payer FROM v_factures_solde
                       WHERE statut IN ('impayee','partielle')
                         AND reste_a_payer>0 ORDER BY date_echeance""")
        return cur.fetchall()

    def historique_sql():
        cur.execute("""SELECT debut, motif FROM rendez_vous
                       WHERE patient_id=%s ORDER BY debut DESC""",
                    (patient_id,))
        return cur.fetchall()

    def historique_mongo():
        return list(mongo.consultations.find(
            {"patient_id": patient_id}).sort("date", -1))

    def diagnostics():
        return list(mongo.consultations.aggregate([
            {"$group": {"_id": {"service": "$service_code",
                                "code": "$diagnostic.code_cim10"},
                        "nb": {"$sum": 1}}},
            {"$sort": {"nb": -1}}]))

    def sous_traitement():
        return list(mongo.consultations.aggregate([
            {"$match": {"prescriptions.medicament": "Metformine"}},
            {"$unwind": "$prescriptions"},
            {"$match": {"prescriptions.medicament": "Metformine"}},
            {"$group": {"_id": "$patient_id", "nb": {"$sum": 1}}}]))

    print(f"Mesures sur {N} exécutions (moyenne) :")
    mesurer("SQL  planning d'un médecin (1 jour)", planning)
    mesurer("SQL  factures impayées", impayees)
    mesurer("SQL  historique RDV d'un patient", historique_sql)
    mesurer("Mongo historique consultations d'un patient", historique_mongo)
    mesurer("Mongo diagnostics fréquents par service", diagnostics)
    mesurer("Mongo patients sous Metformine", sous_traitement)
    conn.close()


if __name__ == "__main__":
    main()
