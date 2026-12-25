// ============================================================
// Confidentialité côté MongoDB : rôles personnalisés.
// Le dossier médical n'est accessible qu'aux rôles médicaux ;
// la facturation et le secrétariat n'ont AUCUN accès Mongo.
// Mots de passe de démonstration, à changer en production.
// Usage (admin) : mongosh "$MONGO_ADMIN_URI" db/mongo/03_roles.js
// ============================================================
const d = db.getSiblingDB(process.env.MONGO_DB || "hopital");

function creerRole(nom, privileges) {
  try { d.dropRole(nom); } catch (e) { /* premier lancement */ }
  d.createRole({ role: nom, privileges: privileges, roles: [] });
  print("rôle créé : " + nom);
}

// Médecin : lecture/écriture du médical, pas de suppression.
creerRole("role_medecin", [
  { resource: { db: d.getName(), collection: "consultations" },
    actions: ["find", "insert", "update"] },
  { resource: { db: d.getName(), collection: "dossiers_medicaux" },
    actions: ["find", "insert", "update"] }
]);

// Lecture seule médicale (audit, statistiques anonymisées).
creerRole("role_lecture_medicale", [
  { resource: { db: d.getName(), collection: "consultations" },
    actions: ["find"] },
  { resource: { db: d.getName(), collection: "dossiers_medicaux" },
    actions: ["find"] }
]);

// Compte applicatif Flask : droits minimaux sur les 2 collections.
function creerUtilisateur(login, pwd, roles) {
  try { d.dropUser(login); } catch (e) { /* premier lancement */ }
  d.createUser({ user: login, pwd: pwd, roles: roles });
  print("utilisateur créé : " + login);
}
creerUtilisateur("app_hopital", "app_hopital_demo", ["role_medecin"]);
creerUtilisateur("audit_lecture", "audit_demo", ["role_lecture_medicale"]);
// Aucun compte Mongo pour secretaire / facturation : par conception.
