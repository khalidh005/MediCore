"""Initialise les deux bases : schéma + rôles PostgreSQL,
validation + index MongoDB. Idempotent.
Usage : python scripts/init_db.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg2
from mongo_schema import appliquer_validation
from pymongo import MongoClient

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PG_DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://hopital:hopital_demo@localhost:5432/hopital")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/hopital")
MONGO_DB = os.environ.get("MONGO_DB", "hopital")


def main():
    with psycopg2.connect(PG_DSN) as conn, conn.cursor() as cur:
        for fichier in ("01_schema.sql", "02_roles.sql"):
            chemin = os.path.join(RACINE, "db", "postgres", fichier)
            with open(chemin, encoding="utf-8") as f:
                cur.execute(f.read())
            print("PostgreSQL :", fichier, "appliqué")
    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)[MONGO_DB]
    appliquer_validation(mongo)
    print("MongoDB : validation $jsonSchema + index appliqués")
    print("Initialisation terminée.")


if __name__ == "__main__":
    main()
