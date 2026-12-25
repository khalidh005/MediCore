// ============================================================
// Validation de schéma JSON (MongoDB $jsonSchema, niveau strict)
// Le contenu médical varie selon le service : on impose le
// noyau commun (patient_id, dates, diagnostic codé) et on
// laisse les champs spécifiques libres (additionalProperties).
// Usage : mongosh "$MONGO_URI" db/mongo/01_validation.js
// ============================================================
const dbName = process.env.MONGO_DB || "hopital";
const d = db.getSiblingDB(dbName);

const uuid = { bsonType: "string",
  pattern: "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
  description: "patient_id : UUID PostgreSQL, clé commune aux deux bases" };

function appliquer(nom, schema) {
  const existante = d.getCollectionNames().includes(nom);
  if (!existante) d.createCollection(nom);
  d.runCommand({ collMod: nom,
    validator: { $jsonSchema: schema },
    validationLevel: "strict",      // toute écriture est contrôlée
    validationAction: "error" });   // document invalide = rejeté
  print("validation appliquée : " + nom);
}

// --- Un dossier médical par patient (antécédents, allergies) ---
appliquer("dossiers_medicaux", {
  bsonType: "object",
  required: ["patient_id", "numero_dossier", "cree_le"],
  properties: {
    patient_id: uuid,
    numero_dossier: { bsonType: "string", pattern: "^PAT-[0-9]{4}-[0-9]{4}$" },
    groupe_sanguin: { enum: ["A+","A-","B+","B-","AB+","AB-","O+","O-"] },
    allergies: { bsonType: "array", items: { bsonType: "string" } },
    antecedents: { bsonType: "array", items: { bsonType: "object",
      required: ["libelle"],
      properties: { libelle: { bsonType: "string" },
                    depuis:  { bsonType: ["int","long"] } } } },
    traitements_chroniques: { bsonType: "array",
      items: { bsonType: "string" } },
    cree_le: { bsonType: "date" },
    maj_le:  { bsonType: "date" }
  }
});

// --- Consultations : examens et prescriptions embarqués,
//     structure variable selon le service (champs libres) ---
appliquer("consultations", {
  bsonType: "object",
  required: ["patient_id", "medecin_id", "service_code", "date",
             "diagnostic"],
  properties: {
    patient_id: uuid,
    numero_dossier: { bsonType: "string" },
    medecin_id: { bsonType: ["int","long"], minimum: 1 },
    service_code: { bsonType: "string",
      enum: ["CARDIO","PEDIA","NEURO","ORTHO","GYNECO","DERMA",
             "OPHTA","URGENCES"] },
    rdv_id: { bsonType: ["int","long","null"] },
    date: { bsonType: "date" },
    motif: { bsonType: "string" },
    diagnostic: { bsonType: "object",
      required: ["code_cim10", "libelle"],
      properties: {
        code_cim10: { bsonType: "string",
                      pattern: "^[A-Z][0-9]{2}(\\.[0-9])?$" },
        libelle: { bsonType: "string", minLength: 3 },
        severite: { enum: ["legere","moderee","severe"] }
      } },
    constantes: { bsonType: "object" },   // tension, poids... selon service
    examens: { bsonType: "array", items: { bsonType: "object",
      required: ["type", "resultat"],
      properties: {
        type: { bsonType: "string" },          // ECG, bilan sanguin, radio...
        resultat: { bsonType: "string" },
        valeurs: { bsonType: "object" }        // libre : glycémie, CRP...
      } } },
    prescriptions: { bsonType: "array", items: { bsonType: "object",
      required: ["medicament", "posologie", "duree_jours"],
      properties: {
        medicament: { bsonType: "string", minLength: 2 },
        dosage: { bsonType: "string" },
        posologie: { bsonType: "string" },
        duree_jours: { bsonType: ["int","long"], minimum: 1, maximum: 365 }
      } } },
    compte_rendu: { bsonType: "string" },
    prochaine_visite: { bsonType: ["date","null"] }
  }
});

// --- Index : historique d'un patient, agrégations par service,
//     recherche de patients sous un traitement ---
d.dossiers_medicaux.createIndex({ patient_id: 1 }, { unique: true });
d.consultations.createIndex({ patient_id: 1, date: -1 });
d.consultations.createIndex({ service_code: 1, "diagnostic.code_cim10": 1 });
d.consultations.createIndex({ "prescriptions.medicament": 1, date: -1 });
d.consultations.createIndex({ medecin_id: 1, date: -1 });
print("index créés");
