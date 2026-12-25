"""Validation $jsonSchema + index MongoDB (miroir Python de
db/mongo/01_validation.js, utilisé par init_db.py et les tests)."""

UUID_PATTERN = (r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
SERVICES = ["CARDIO", "PEDIA", "NEURO", "ORTHO", "GYNECO", "DERMA",
            "OPHTA", "URGENCES"]

VALIDATORS = {
    "dossiers_medicaux": {"$jsonSchema": {
        "bsonType": "object",
        "required": ["patient_id", "numero_dossier", "cree_le"],
        "properties": {
            "patient_id": {"bsonType": "string", "pattern": UUID_PATTERN},
            "numero_dossier": {"bsonType": "string",
                               "pattern": r"^PAT-[0-9]{4}-[0-9]{4}$"},
            "groupe_sanguin": {"enum": ["A+", "A-", "B+", "B-", "AB+",
                                        "AB-", "O+", "O-"]},
            "allergies": {"bsonType": "array",
                          "items": {"bsonType": "string"}},
            "antecedents": {"bsonType": "array", "items": {
                "bsonType": "object", "required": ["libelle"],
                "properties": {"libelle": {"bsonType": "string"},
                               "depuis": {"bsonType": ["int", "long"]}}}},
            "traitements_chroniques": {"bsonType": "array",
                                       "items": {"bsonType": "string"}},
            "cree_le": {"bsonType": "date"},
            "maj_le": {"bsonType": "date"},
        }}},
    "consultations": {"$jsonSchema": {
        "bsonType": "object",
        "required": ["patient_id", "medecin_id", "service_code", "date",
                     "diagnostic"],
        "properties": {
            "patient_id": {"bsonType": "string", "pattern": UUID_PATTERN},
            "numero_dossier": {"bsonType": "string"},
            "medecin_id": {"bsonType": ["int", "long"], "minimum": 1},
            "service_code": {"bsonType": "string", "enum": SERVICES},
            "rdv_id": {"bsonType": ["int", "long", "null"]},
            "date": {"bsonType": "date"},
            "motif": {"bsonType": "string"},
            "diagnostic": {"bsonType": "object",
                           "required": ["code_cim10", "libelle"],
                           "properties": {
                               "code_cim10": {"bsonType": "string",
                                              "pattern": r"^[A-Z][0-9]{2}(\.[0-9])?$"},
                               "libelle": {"bsonType": "string",
                                           "minLength": 3},
                               "severite": {"enum": ["legere", "moderee",
                                                     "severe"]}}},
            "constantes": {"bsonType": "object"},
            "examens": {"bsonType": "array", "items": {
                "bsonType": "object", "required": ["type", "resultat"],
                "properties": {"type": {"bsonType": "string"},
                               "resultat": {"bsonType": "string"},
                               "valeurs": {"bsonType": "object"}}}},
            "prescriptions": {"bsonType": "array", "items": {
                "bsonType": "object",
                "required": ["medicament", "posologie", "duree_jours"],
                "properties": {
                    "medicament": {"bsonType": "string", "minLength": 2},
                    "dosage": {"bsonType": "string"},
                    "posologie": {"bsonType": "string"},
                    "duree_jours": {"bsonType": ["int", "long"],
                                    "minimum": 1, "maximum": 365}}}},
            "compte_rendu": {"bsonType": "string"},
            "prochaine_visite": {"bsonType": ["date", "null"]},
        }}},
}

INDEXES = [
    ("dossiers_medicaux", [("patient_id", 1)], {"unique": True}),
    ("consultations", [("patient_id", 1), ("date", -1)], {}),
    ("consultations", [("service_code", 1),
                       ("diagnostic.code_cim10", 1)], {}),
    ("consultations", [("prescriptions.medicament", 1), ("date", -1)], {}),
    ("consultations", [("medecin_id", 1), ("date", -1)], {}),
]


def appliquer_validation(db):
    """Crée les collections si besoin et (ré)applique les validateurs."""
    existantes = db.list_collection_names()
    for nom, validator in VALIDATORS.items():
        if nom not in existantes:
            db.create_collection(nom, validator=validator,
                                 validationLevel="strict",
                                 validationAction="error")
        else:
            db.command("collMod", nom, validator=validator,
                       validationLevel="strict",
                       validationAction="error")
    for collection, keys, options in INDEXES:
        db[collection].create_index(keys, **options)
