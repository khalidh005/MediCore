"""Tests unitaires (sans bases) + intégration optionnelle.
Intégration : TEST_INTEGRATION=1 pytest tests -q
(bases lancées et seedées, DATABASE_URL/MONGO_URI positionnés).
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import pytest
from donnees import CATALOGUE, SERVICES
from mongo_schema import SERVICES as SERVICES_MONGO
from mongo_schema import VALIDATORS


def test_services_coherents():
    assert [s[0] for s in SERVICES] == SERVICES_MONGO
    assert set(CATALOGUE) == set(SERVICES_MONGO)


def test_codes_cim10_valides():
    motif = re.compile(r"^[A-Z][0-9]{2}(\.[0-9])?$")
    for service, cat in CATALOGUE.items():
        for code, libelle in cat["diagnostics"]:
            assert motif.match(code), (service, code)
            assert len(libelle) >= 3


def test_validateurs_mongo():
    for collection in ("dossiers_medicaux", "consultations"):
        schema = VALIDATORS[collection]["$jsonSchema"]
        assert "patient_id" in schema["required"]
        pattern = schema["properties"]["patient_id"]["pattern"]
        assert re.match(pattern,
                        "123e4567-e89b-12d3-a456-426614174000")
        assert not re.match(pattern, "pas-un-uuid")


def test_constantes_par_service():
    from seed import constantes
    for service in SERVICES_MONGO:
        assert set(constantes(service)) == set(
            CATALOGUE[service]["constantes"])


@pytest.mark.skipif(os.environ.get("TEST_INTEGRATION") != "1",
                    reason="intégration : TEST_INTEGRATION=1 requis")
def test_integration_bases():
    import psycopg2
    from pymongo import MongoClient
    from pymongo.errors import WriteError
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM patients")
    assert cur.fetchone()[0] > 0
    mongo = MongoClient(os.environ["MONGO_URI"])[
        os.environ.get("MONGO_DB", "hopital")]
    assert mongo.consultations.count_documents({}) > 0
    with pytest.raises(WriteError):
        mongo.consultations.insert_one({"patient_id": "invalide"})
    conn.close()
