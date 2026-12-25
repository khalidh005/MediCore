// ============================================================
// Agrégations MongoDB demandées (+ historique complet)
// Usage : mongosh "$MONGO_URI" db/mongo/02_aggregations.js
// ============================================================
const d = db.getSiblingDB(process.env.MONGO_DB || "hopital");

// A1. Diagnostics les plus fréquents par service (top 5 par service)
print("== A1. Diagnostics fréquents par service ==");
printjson(d.consultations.aggregate([
  { $group: { _id: { service: "$service_code",
                     code: "$diagnostic.code_cim10",
                     libelle: "$diagnostic.libelle" },
              nb: { $sum: 1 } } },
  { $sort: { "_id.service": 1, nb: -1 } },
  { $group: { _id: "$_id.service",
              top: { $push: { code: "$_id.code",
                              libelle: "$_id.libelle", nb: "$nb" } },
              total: { $sum: "$nb" } } },
  { $project: { _id: 0, service: "$_id", total_consultations: "$total",
                top5: { $slice: ["$top", 5] } } },
  { $sort: { service: 1 } }
]).toArray());

// A2. Patients sous un traitement donné (ici : Metformine),
//     dernière prescription par patient
print("== A2. Patients sous Metformine ==");
printjson(d.consultations.aggregate([
  { $match: { "prescriptions.medicament": "Metformine" } },
  { $unwind: "$prescriptions" },
  { $match: { "prescriptions.medicament": "Metformine" } },
  { $sort: { date: -1 } },
  { $group: { _id: "$patient_id",
              numero_dossier: { $first: "$numero_dossier" },
              derniere_prescription: { $first: "$date" },
              posologie: { $first: "$prescriptions.posologie" },
              nb_prescriptions: { $sum: 1 } } },
  { $sort: { derniere_prescription: -1 } }
]).toArray());

// A3. Historique médical complet d'un patient (objectif du projet)
//     Remplacer l'UUID par celui d'un patient PostgreSQL.
const patientId = "00000000-0000-0000-0000-000000000000";
print("== A3. Historique complet du patient " + patientId + " ==");
printjson(d.consultations.find({ patient_id: patientId })
  .sort({ date: -1 }).toArray());

// A4. Activité par service et par mois (consultations, examens)
print("== A4. Activité mensuelle par service ==");
printjson(d.consultations.aggregate([
  { $group: { _id: { service: "$service_code",
                     mois: { $dateToString: { format: "%Y-%m",
                                               date: "$date" } } },
              consultations: { $sum: 1 },
              examens: { $sum: { $size: { $ifNull: ["$examens", []] } } },
              prescriptions: { $sum: { $size:
                { $ifNull: ["$prescriptions", []] } } } } },
  { $sort: { "_id.mois": -1, consultations: -1 } },
  { $limit: 24 }
]).toArray());
