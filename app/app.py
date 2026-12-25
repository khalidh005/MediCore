"""Dossier patient hospitalier — application Flask unique.

PostgreSQL porte l'administratif strict (patients, médecins,
services, rendez-vous, facturation) ; MongoDB porte le médical
variable (dossiers, consultations, examens, prescriptions).
Clé commune : patient_id (UUID PostgreSQL, chaîne dans MongoDB).

Cohérence : création d'un patient = transaction SQL (patient +
événement d'outbox), puis création du dossier MongoDB. Si Mongo
échoue, l'événement reste 'echec' et peut être rejoué
(POST /sync/rejouer) : jamais d'incohérence silencieuse.
"""
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from functools import wraps

import psycopg2
import psycopg2.errors
import psycopg2.extras
from flask import (Flask, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from pymongo import MongoClient
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-a-changer")

PG_DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://hopital:hopital_demo@localhost:5432/hopital")
MONGO_URI = os.environ.get(
    "MONGO_URI", "mongodb://localhost:27017/hopital")
MONGO_DB = os.environ.get("MONGO_DB", "hopital")

_mongo_client = None


def get_pg():
    return psycopg2.connect(PG_DSN)


def get_mongo():
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    return _mongo_client[MONGO_DB]


def pg_query(sql, params=(), one=False):
    with get_pg() as conn, conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


# ---------------------------------------------------------------- auth
def login_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "login" not in session:
                return redirect(url_for("login"))
            if roles and session.get("role") not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = pg_query(
            "SELECT * FROM utilisateurs WHERE login=%s AND actif",
            (request.form["login"],), one=True)
        if user and check_password_hash(user["mot_de_passe_hash"],
                                        request.form["mot_de_passe"]):
            session.update(login=user["login"], role=user["role"],
                           medecin_id=user["medecin_id"])
            return redirect(url_for("dashboard"))
        flash("Identifiants incorrects.", "erreur")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------- pages
@app.route("/")
@login_required()
def dashboard():
    stats = pg_query("""
        SELECT (SELECT COUNT(*) FROM patients)    AS patients,
               (SELECT COUNT(*) FROM medecins WHERE actif) AS medecins,
               (SELECT COUNT(*) FROM rendez_vous
                 WHERE debut::date = CURRENT_DATE
                   AND statut IN ('planifie','confirme')) AS rdv_aujourdhui,
               (SELECT COUNT(*) FROM v_factures_solde
                 WHERE statut IN ('impayee','partielle')
                   AND reste_a_payer > 0) AS factures_impayees,
               (SELECT COALESCE(SUM(reste_a_payer),0) FROM v_factures_solde
                 WHERE statut IN ('impayee','partielle')) AS montant_impaye,
               (SELECT COUNT(*) FROM evenements_sync
                 WHERE statut <> 'termine') AS sync_en_attente
    """, one=True)
    consultations = None
    if session["role"] in ("admin", "medecin"):
        try:
            consultations = get_mongo().consultations.count_documents({})
        except Exception:
            consultations = None
    return render_template("dashboard.html", stats=stats,
                           consultations=consultations)


@app.route("/patients")
@login_required("admin", "medecin", "secretaire")
def patients():
    q = request.args.get("q", "").strip()
    rows = pg_query("""
        SELECT patient_id, numero_dossier, nom, prenom, date_naissance,
               sexe, telephone
        FROM patients
        WHERE %s = '' OR lower(nom) LIKE lower(%s)
           OR lower(prenom) LIKE lower(%s)
           OR numero_dossier ILIKE %s OR cin ILIKE %s
        ORDER BY nom, prenom LIMIT 50
    """, (q, f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%"))
    return render_template("patients.html", patients=rows, q=q)


def historique_patient(patient_id):
    """Reconstitution complète : administratif (SQL) + médical (Mongo)."""
    patient = pg_query("SELECT * FROM patients WHERE patient_id=%s",
                       (patient_id,), one=True)
    if not patient:
        return None
    rdv = pg_query("""
        SELECT r.debut, r.fin, r.motif, r.statut,
               m.nom AS medecin_nom, m.prenom AS medecin_prenom,
               s.nom AS service
        FROM rendez_vous r
        JOIN medecins m ON m.medecin_id = r.medecin_id
        JOIN services s ON s.service_id = r.service_id
        WHERE r.patient_id = %s ORDER BY r.debut DESC LIMIT 50
    """, (patient_id,))
    factures = pg_query("""
        SELECT numero, date_emission, date_echeance, statut, total,
               total_paye, reste_a_payer
        FROM v_factures_solde WHERE patient_id=%s
        ORDER BY date_emission DESC LIMIT 50
    """, (patient_id,))
    dossier, consultations = None, []
    if session.get("role") in ("admin", "medecin"):
        db = get_mongo()
        dossier = db.dossiers_medicaux.find_one(
            {"patient_id": str(patient_id)}, {"_id": 0})
        consultations = list(db.consultations.find(
            {"patient_id": str(patient_id)}, {"_id": 0})
            .sort("date", -1).limit(100))
    return {"patient": patient, "rendez_vous": rdv,
            "factures": factures, "dossier": dossier,
            "consultations": consultations}


@app.route("/patients/<patient_id>")
@login_required("admin", "medecin", "secretaire")
def patient_detail(patient_id):
    try:
        uuid.UUID(patient_id)
    except ValueError:
        abort(404)
    data = historique_patient(patient_id)
    if not data:
        abort(404)
    return render_template("patient.html", **data)


@app.route("/api/patients/<patient_id>/historique")
@login_required("admin", "medecin")
def api_historique(patient_id):
    data = historique_patient(patient_id)
    if not data:
        return jsonify(erreur="patient introuvable"), 404
    return jsonify(data)


@app.route("/planning")
@login_required("admin", "medecin", "secretaire")
def planning():
    medecins = pg_query(
        "SELECT medecin_id, nom, prenom, specialite FROM medecins "
        "WHERE actif ORDER BY nom")
    medecin_id = request.args.get("medecin_id", type=int) or (
        medecins[0]["medecin_id"] if medecins else None)
    jour = request.args.get("date") or date.today().isoformat()
    rows = pg_query("""
        SELECT r.debut, r.fin, r.motif, r.statut, p.numero_dossier,
               p.nom, p.prenom, s.nom AS service
        FROM rendez_vous r
        JOIN patients p ON p.patient_id = r.patient_id
        JOIN services s ON s.service_id = r.service_id
        WHERE r.medecin_id = %s AND r.debut >= %s::date
          AND r.debut < %s::date + INTERVAL '1 day'
          AND r.statut IN ('planifie','confirme','termine')
        ORDER BY r.debut
    """, (medecin_id, jour, jour))
    return render_template("planning.html", medecins=medecins, rows=rows,
                           medecin_id=medecin_id, jour=jour)


@app.route("/rendez-vous/nouveau", methods=["GET", "POST"])
@login_required("admin", "secretaire")
def nouveau_rdv():
    medecins = pg_query("""
        SELECT m.medecin_id, m.nom, m.prenom, m.specialite,
               m.service_id, s.nom AS service_nom, s.code AS service_code
        FROM medecins m
        JOIN services s ON s.service_id = m.service_id
        WHERE m.actif
        ORDER BY s.nom, m.nom, m.prenom
    """)
    durees_valides = (15, 20, 30, 45, 60)
    form = {
        "numero_dossier": request.args.get("numero_dossier", "").strip(),
        "medecin_id": request.args.get("medecin_id", "").strip(),
        "date": request.args.get("date") or date.today().isoformat(),
        "heure": "09:00",
        "duree": "30",
        "motif": "",
    }
    if not form["medecin_id"] and medecins:
        form["medecin_id"] = str(medecins[0]["medecin_id"])

    if request.method == "POST":
        f = request.form
        form = {
            "numero_dossier": f.get("numero_dossier", "").strip(),
            "medecin_id": f.get("medecin_id", "").strip(),
            "date": f.get("date", "").strip(),
            "heure": f.get("heure", "").strip(),
            "duree": f.get("duree", "30").strip(),
            "motif": f.get("motif", "").strip(),
        }
        numero = form["numero_dossier"].upper()

        if not all([numero, form["medecin_id"], form["date"],
                    form["heure"], form["duree"], form["motif"]]):
            flash("Veuillez remplir tous les champs obligatoires.", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        try:
            duree = int(form["duree"])
            if duree not in durees_valides:
                raise ValueError("durée invalide")
        except ValueError:
            flash("Durée invalide. Choisissez 15, 20, 30, 45 ou 60 minutes.",
                  "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        try:
            medecin_id_val = int(form["medecin_id"])
        except ValueError:
            flash("Médecin invalide.", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        try:
            debut = datetime.fromisoformat(f"{form['date']}T{form['heure']}")
            fin = debut + timedelta(minutes=duree)
        except ValueError:
            flash("Date ou heure invalide.", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        patient = pg_query(
            "SELECT patient_id, numero_dossier, nom, prenom "
            "FROM patients WHERE UPPER(numero_dossier) = %s",
            (numero,), one=True)
        if not patient:
            flash(f"Patient introuvable : aucun dossier ne correspond à "
                  f"« {numero} ».", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        medecin = pg_query(
            "SELECT medecin_id, service_id, nom, prenom "
            "FROM medecins WHERE medecin_id = %s AND actif",
            (medecin_id_val,), one=True)
        if not medecin:
            flash("Médecin introuvable ou inactif.", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        try:
            with get_pg() as conn, conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO rendez_vous
                        (patient_id, medecin_id, service_id, debut, fin, motif, statut)
                    VALUES (%s, %s, %s, %s, %s, %s, 'planifie')
                """, (patient["patient_id"], medecin["medecin_id"],
                      medecin["service_id"], debut, fin, form["motif"]))
        except psycopg2.errors.ExclusionViolation:
            flash("Créneau occupé : ce médecin a déjà un rendez-vous actif "
                  "qui chevauche cet horaire.", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)
        except psycopg2.Error as exc:
            if exc.pgcode == "23P01":
                flash("Créneau occupé : ce médecin a déjà un rendez-vous actif "
                      "qui chevauche cet horaire.", "erreur")
            else:
                flash("Impossible d'enregistrer le rendez-vous : vérifiez les "
                      "informations saisies.", "erreur")
            return render_template("nouveau_rdv.html", medecins=medecins,
                                   form=form, durees=durees_valides)

        flash(f"Rendez-vous créé pour {patient['numero_dossier']} le "
              f"{form['date']} à {form['heure']} ({duree} min).", "ok")
        return redirect(url_for("planning", medecin_id=medecin["medecin_id"],
                                date=form["date"]))

    return render_template("nouveau_rdv.html", medecins=medecins,
                           form=form, durees=durees_valides)


@app.route("/factures")
@login_required("admin", "facturation")
def factures():
    rows = pg_query("""
        SELECT v.numero, p.numero_dossier, p.nom, p.prenom,
               v.date_emission, v.date_echeance, v.total, v.total_paye,
               v.reste_a_payer,
               GREATEST(CURRENT_DATE - v.date_echeance, 0) AS jours_retard
        FROM v_factures_solde v
        JOIN patients p ON p.patient_id = v.patient_id
        WHERE v.statut IN ('impayee','partielle') AND v.reste_a_payer > 0
        ORDER BY v.date_echeance LIMIT 200
    """)
    return render_template("factures.html", rows=rows)


@app.route("/statistiques")
@login_required("admin", "medecin")
def statistiques():
    db = get_mongo()
    diagnostics = list(db.consultations.aggregate([
        {"$group": {"_id": {"service": "$service_code",
                            "code": "$diagnostic.code_cim10",
                            "libelle": "$diagnostic.libelle"},
                    "nb": {"$sum": 1}}},
        {"$sort": {"_id.service": 1, "nb": -1}},
        {"$group": {"_id": "$_id.service",
                    "top": {"$push": {"code": "$_id.code",
                                      "libelle": "$_id.libelle",
                                      "nb": "$nb"}},
                    "total": {"$sum": "$nb"}}},
        {"$project": {"_id": 0, "service": "$_id",
                      "total": "$total",
                      "top5": {"$slice": ["$top", 5]}}},
        {"$sort": {"service": 1}},
    ]))
    medicament = request.args.get("medicament", "Metformine").strip()
    sous_traitement = list(db.consultations.aggregate([
        {"$match": {"prescriptions.medicament": medicament}},
        {"$unwind": "$prescriptions"},
        {"$match": {"prescriptions.medicament": medicament}},
        {"$sort": {"date": -1}},
        {"$group": {"_id": "$patient_id",
                    "numero_dossier": {"$first": "$numero_dossier"},
                    "derniere": {"$first": "$date"},
                    "posologie": {"$first": "$prescriptions.posologie"},
                    "nb": {"$sum": 1}}},
        {"$sort": {"derniere": -1}}, {"$limit": 100},
    ]))
    return render_template("statistiques.html", diagnostics=diagnostics,
                           medicament=medicament,
                           sous_traitement=sous_traitement)


# ------------------------------------------------- écritures + cohérence
def synchroniser_dossier(patient_id, numero_dossier, groupe_sanguin=None):
    """Crée le dossier MongoDB et clôt l'événement d'outbox.
    Lève une exception si Mongo est indisponible (événement 'echec')."""
    db = get_mongo()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.dossiers_medicaux.update_one(
        {"patient_id": str(patient_id)},
        {"$setOnInsert": {
            "patient_id": str(patient_id),
            "numero_dossier": numero_dossier,
            "groupe_sanguin": groupe_sanguin or "O+",
            "allergies": [], "antecedents": [],
            "traitements_chroniques": [],
            "cree_le": now, "maj_le": now}},
        upsert=True)  # idempotent : rejouable sans doublon


def marquer_sync(patient_id, statut, erreur=None):
    with get_pg() as conn, conn.cursor() as cur:
        cur.execute("""
            UPDATE evenements_sync
            SET statut=%s, tentatives=tentatives+1,
                derniere_erreur=%s,
                traite_le=CASE WHEN %s='termine' THEN now() ELSE traite_le END
            WHERE patient_id=%s AND type_evenement='creation_dossier'
              AND statut <> 'termine'
        """, (statut, erreur, statut, patient_id))


@app.route("/patients/nouveau", methods=["GET", "POST"])
@login_required("admin", "secretaire")
def nouveau_patient():
    if request.method == "POST":
        f = request.form
        try:
            with get_pg() as conn, conn.cursor(
                    cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    "SELECT COALESCE(MAX(CAST(split_part(numero_dossier,"
                    "'-',3) AS INTEGER)),0)+1 AS n FROM patients")
                numero = f"PAT-{date.today().year}-{cur.fetchone()['n']:04d}"
                cur.execute("""
                    INSERT INTO patients (numero_dossier, cin, nom, prenom,
                        date_naissance, sexe, telephone, email, adresse,
                        groupe_sanguin)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    RETURNING patient_id
                """, (numero, f["cin"], f["nom"], f["prenom"],
                      f["date_naissance"], f["sexe"], f.get("telephone"),
                      f.get("email") or None, f.get("adresse"),
                      f.get("groupe_sanguin") or None))
                patient_id = cur.fetchone()["patient_id"]
                cur.execute("""
                    INSERT INTO evenements_sync
                        (type_evenement, patient_id, payload)
                    VALUES ('creation_dossier', %s, %s)
                """, (patient_id, psycopg2.extras.Json(
                    {"numero_dossier": numero,
                     "groupe_sanguin": f.get("groupe_sanguin")})))
            # Transaction SQL validée : on tente la partie Mongo.
            try:
                synchroniser_dossier(patient_id, numero,
                                     f.get("groupe_sanguin"))
                marquer_sync(patient_id, "termine")
                flash(f"Patient {numero} créé dans les deux bases.", "ok")
            except Exception as exc:  # Mongo en panne : on journalise
                marquer_sync(patient_id, "echec", str(exc)[:500])
                flash(f"Patient {numero} créé (SQL). Dossier Mongo en "
                      "attente de synchronisation.", "erreur")
            return redirect(url_for("patient_detail",
                                    patient_id=patient_id))
        except psycopg2.Error as exc:
            flash(f"Refusé par PostgreSQL : {exc.pgerror or exc}", "erreur")
    return render_template("nouveau_patient.html")


@app.route("/patients/<patient_id>/consultations", methods=["POST"])
@login_required("admin", "medecin")
def nouvelle_consultation(patient_id):
    patient = pg_query(
        "SELECT numero_dossier FROM patients WHERE patient_id=%s",
        (patient_id,), one=True)
    if not patient:  # pas de document médical orphelin
        abort(404)
    f = request.form
    medecin = pg_query("""
        SELECT m.medecin_id, s.code AS service_code
        FROM medecins m JOIN services s ON s.service_id=m.service_id
        WHERE m.medecin_id=%s
    """, (f.get("medecin_id", type=int) or session.get("medecin_id"),),
        one=True)
    if not medecin:
        flash("Médecin introuvable.", "erreur")
        return redirect(url_for("patient_detail", patient_id=patient_id))
    prescriptions = []
    if f.get("medicament"):
        prescriptions.append({
            "medicament": f["medicament"],
            "dosage": f.get("dosage", ""),
            "posologie": f.get("posologie", "1 fois par jour"),
            "duree_jours": int(f.get("duree_jours") or 30)})
    doc = {
        "patient_id": str(patient_id),
        "numero_dossier": patient["numero_dossier"],
        "medecin_id": medecin["medecin_id"],
        "service_code": medecin["service_code"],
        "date": datetime.now(timezone.utc).replace(tzinfo=None),
        "motif": f.get("motif", ""),
        "diagnostic": {"code_cim10": f["code_cim10"].upper(),
                       "libelle": f["libelle"],
                       "severite": f.get("severite", "moderee")},
        "examens": [], "prescriptions": prescriptions,
        "compte_rendu": f.get("compte_rendu", ""),
    }
    try:
        get_mongo().consultations.insert_one(doc)  # validé par $jsonSchema
        flash("Consultation enregistrée.", "ok")
    except Exception as exc:
        flash(f"Document rejeté par MongoDB : {exc}", "erreur")
    return redirect(url_for("patient_detail", patient_id=patient_id))


@app.route("/sync/rejouer", methods=["POST"])
@login_required("admin")
def rejouer_sync():
    en_attente = pg_query("""
        SELECT e.patient_id, e.payload, p.numero_dossier, p.groupe_sanguin
        FROM evenements_sync e
        JOIN patients p ON p.patient_id = e.patient_id
        WHERE e.statut <> 'termine' ORDER BY e.cree_le
    """)
    ok = 0
    for ev in en_attente:
        try:
            synchroniser_dossier(ev["patient_id"], ev["numero_dossier"],
                                 ev["groupe_sanguin"])
            marquer_sync(ev["patient_id"], "termine")
            ok += 1
        except Exception as exc:
            marquer_sync(ev["patient_id"], "echec", str(exc)[:500])
    flash(f"Synchronisation rejouée : {ok}/{len(en_attente)} réussie(s).",
          "ok" if ok == len(en_attente) else "erreur")
    return redirect(url_for("dashboard"))


@app.route("/api/health")
def health():
    etat = {"postgres": "ko", "mongo": "ko"}
    try:
        pg_query("SELECT 1", one=True)
        etat["postgres"] = "ok"
    except Exception:
        pass
    try:
        get_mongo().command("ping")
        etat["mongo"] = "ok"
    except Exception:
        pass
    code = 200 if all(v == "ok" for v in etat.values()) else 503
    return jsonify(etat), code


@app.errorhandler(403)
def interdit(_):
    return render_template("403.html"), 403


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
