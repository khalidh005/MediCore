"""Génère un jeu de données réaliste et cohérent dans les 2 bases.

Volumes par défaut (modifiables) : 8 services, 40 médecins,
500 patients, ~3 000 rendez-vous, ~2 200 consultations MongoDB,
factures pour les rendez-vous terminés.
Usage : python scripts/seed.py [--patients 500] [--rdv 3000] [--reset]
"""
import argparse
import os
import random
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg2
import psycopg2.extras
from donnees import (ALLERGIES, ANTECEDENTS, CATALOGUE, GROUPES, MOTIFS,
                     NOMS, PRENOMS_F, PRENOMS_M, PRESTATIONS, SERVICES,
                     VILLES)
from mongo_schema import appliquer_validation
from pymongo import MongoClient
from werkzeug.security import generate_password_hash

PG_DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://hopital:hopital_demo@localhost:5432/hopital")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/hopital")
MONGO_DB = os.environ.get("MONGO_DB", "hopital")
rng = random.Random(42)  # reproductible


def constantes(service):
    valeurs = {"tension_sys": rng.randint(105, 165),
               "tension_dia": rng.randint(60, 105),
               "frequence_cardiaque": rng.randint(55, 105),
               "poids_kg": round(rng.uniform(12, 95), 1),
               "temperature": round(rng.uniform(36.2, 39.4), 1),
               "taille_cm": rng.randint(95, 185),
               "score_glasgow": rng.randint(13, 15),
               "douleur_eva": rng.randint(0, 9),
               "mobilite": rng.choice(["normale", "réduite", "très réduite"]),
               "semaine_grossesse": rng.randint(6, 39),
               "surface_atteinte_pct": rng.randint(2, 45),
               "acuite_visuelle": round(rng.uniform(0.1, 1.0), 2),
               "pression_oculaire": rng.randint(12, 28),
               "saturation_o2": rng.randint(92, 100),
               "glycemie": round(rng.uniform(0.7, 2.6), 2)}
    return {c: valeurs[c] for c in CATALOGUE[service]["constantes"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--patients", type=int, default=500)
    ap.add_argument("--rdv", type=int, default=3000)
    ap.add_argument("--reset", action="store_true",
                    help="vide les tables/collections avant génération")
    args = ap.parse_args()

    conn = psycopg2.connect(PG_DSN)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)[MONGO_DB]
    appliquer_validation(mongo)

    if args.reset:
        cur.execute("""TRUNCATE evenements_sync, paiements, lignes_facture,
                       factures, rendez_vous, utilisateurs, patients,
                       medecins, services RESTART IDENTITY CASCADE""")
        mongo.consultations.delete_many({})
        mongo.dossiers_medicaux.delete_many({})

    # --- services + médecins (5 par service) ---
    service_ids = {}
    for code, nom, bat, tel in SERVICES:
        cur.execute("""INSERT INTO services(code,nom,batiment,telephone)
                       VALUES (%s,%s,%s,%s)
                       ON CONFLICT (code) DO UPDATE SET nom=EXCLUDED.nom
                       RETURNING service_id""", (code, nom, bat, tel))
        service_ids[code] = cur.fetchone()["service_id"]
    medecins = []  # (medecin_id, service_code)
    n = 0
    for code, nom_service, *_ in SERVICES:
        for _ in range(5):
            n += 1
            sexe = rng.choice("MF")
            prenom = rng.choice(PRENOMS_M if sexe == "M" else PRENOMS_F)
            nom = rng.choice(NOMS)
            cur.execute("""INSERT INTO medecins(matricule,nom,prenom,
                           specialite,email,telephone,service_id)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)
                           ON CONFLICT (matricule) DO UPDATE
                             SET nom=EXCLUDED.nom
                           RETURNING medecin_id""",
                        (f"MED-{n:03d}", nom, prenom, nom_service,
                         f"dr.{prenom.split()[0].lower()}.{nom.lower().replace(' ', '')}{n}@hopital.ma",
                         f"06{rng.randint(10000000, 99999999)}",
                         service_ids[code]))
            medecins.append((cur.fetchone()["medecin_id"], code))

    # --- comptes de démonstration ---
    for login, pwd, role, med in [
            ("admin", "admin123", "admin", None),
            ("medecin", "medecin123", "medecin", medecins[0][0]),
            ("secretaire", "secretaire123", "secretaire", None),
            ("facturation", "facturation123", "facturation", None)]:
        cur.execute("""INSERT INTO utilisateurs(login,mot_de_passe_hash,
                       role,medecin_id) VALUES (%s,%s,%s,%s)
                       ON CONFLICT (login) DO UPDATE
                         SET mot_de_passe_hash=EXCLUDED.mot_de_passe_hash,
                             role=EXCLUDED.role,
                             medecin_id=EXCLUDED.medecin_id""",
                    (login, generate_password_hash(pwd), role, med))

    # --- patients + dossiers Mongo (clé commune patient_id) ---
    patients = []  # (patient_id str, numero_dossier, groupe)
    annee = date.today().year
    for i in range(1, args.patients + 1):
        sexe = rng.choice("MF")
        prenom = rng.choice(PRENOMS_M if sexe == "M" else PRENOMS_F)
        nom = rng.choice(NOMS)
        naissance = date(rng.randint(1938, 2024), rng.randint(1, 12),
                         rng.randint(1, 28))
        groupe = rng.choice(GROUPES)
        numero = f"PAT-{annee}-{i:04d}"
        cur.execute("""INSERT INTO patients(numero_dossier,cin,nom,prenom,
                       date_naissance,sexe,telephone,email,adresse,
                       groupe_sanguin)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (numero_dossier) DO NOTHING
                       RETURNING patient_id""",
                    (numero, f"{rng.choice('ABCDEFGH')}{rng.randint(100000, 999999)}",
                     nom, prenom, naissance, sexe,
                     f"06{rng.randint(10000000, 99999999)}",
                     f"{prenom.split()[0].lower()}.{nom.lower().replace(' ', '')}{i}@exemple.ma",
                     f"{rng.randint(1, 200)}, rue {rng.choice(NOMS)}, {rng.choice(VILLES)}",
                     groupe))
        row = cur.fetchone()
        if not row:
            continue
        pid = str(row["patient_id"])
        patients.append((pid, numero, groupe))
        cur.execute("""INSERT INTO evenements_sync(type_evenement,
                       patient_id,payload,statut,traite_le)
                       VALUES ('creation_dossier',%s,%s,'termine',now())""",
                    (pid, psycopg2.extras.Json({"numero_dossier": numero})))
    conn.commit()

    now = datetime.now()
    mongo.dossiers_medicaux.insert_many([{
        "patient_id": pid, "numero_dossier": numero,
        "groupe_sanguin": groupe,
        "allergies": rng.sample(ALLERGIES, rng.randint(0, 2)),
        "antecedents": [{"libelle": a, "depuis": rng.randint(2008, 2024)}
                        for a in rng.sample(ANTECEDENTS, rng.randint(0, 3))],
        "traitements_chroniques": [],
        "cree_le": now, "maj_le": now,
    } for pid, numero, groupe in patients])

    # --- rendez-vous : créneaux sans chevauchement par médecin ---
    # Passé (terminés/annulés/absents) + futur (planifiés/confirmés).
    consultations, factures = [], 0
    slots_par_medecin = {}
    base = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
    for k in range(args.rdv):
        medecin_id, service_code = rng.choice(medecins)
        pid, numero, _ = rng.choice(patients)
        jour = rng.randint(-180, 30)
        heure = rng.choice([8, 9, 10, 11, 14, 15, 16])
        minute = rng.choice([0, 30])
        debut = base + timedelta(days=jour, hours=heure - 8, minutes=minute)
        # décale jusqu'à trouver un créneau libre pour ce médecin
        occupes = slots_par_medecin.setdefault(medecin_id, set())
        while debut in occupes:
            debut += timedelta(minutes=30)
        occupes.add(debut)
        fin = debut + timedelta(minutes=30)
        passe = debut < datetime.now()
        statut = (rng.choices(["termine", "annule", "absent"],
                              weights=[85, 8, 7])[0] if passe
                  else rng.choice(["planifie", "confirme"]))
        cur.execute("""INSERT INTO rendez_vous(patient_id,medecin_id,
                       service_id,debut,fin,motif,statut)
                       VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING rdv_id""",
                    (pid, medecin_id, service_ids[service_code], debut, fin,
                     rng.choice(MOTIFS), statut))
        rdv_id = cur.fetchone()["rdv_id"]

        if statut == "termine":
            cat = CATALOGUE[service_code]
            code_cim, libelle = rng.choice(cat["diagnostics"])
            prescriptions = [{
                "medicament": med, "dosage": dosage,
                "posologie": rng.choice(["1 fois par jour",
                                         "2 fois par jour",
                                         "3 fois par jour",
                                         "1 fois par semaine"]),
                "duree_jours": rng.choice([7, 14, 30, 60, 90]),
            } for med, dosage in rng.sample(
                cat["medicaments"], rng.randint(1, min(3, len(cat["medicaments"]))))]
            # Diabète (E11.9) -> Metformine systématique, suivi réel.
            if code_cim == "E11.9" and not any(
                    p["medicament"] == "Metformine" for p in prescriptions):
                prescriptions.append({"medicament": "Metformine",
                                      "dosage": "850 mg",
                                      "posologie": "2 fois par jour",
                                      "duree_jours": 90})
            consultations.append({
                "patient_id": pid, "numero_dossier": numero,
                "medecin_id": medecin_id, "service_code": service_code,
                "rdv_id": rdv_id, "date": debut,
                "motif": rng.choice(MOTIFS),
                "diagnostic": {"code_cim10": code_cim, "libelle": libelle,
                               "severite": rng.choice(
                                   ["legere", "moderee", "severe"])},
                "constantes": constantes(service_code),
                "examens": [{"type": ex,
                             "resultat": rng.choice(
                                 ["Normal", "À surveiller",
                                  "Anomalie légère", "Satisfaisant"]),
                             "valeurs": {}}
                            for ex in rng.sample(
                                cat["examens"],
                                rng.randint(0, min(2, len(cat["examens"]))))],
                "prescriptions": prescriptions,
                "compte_rendu": f"Consultation {libelle.lower()} : "
                                "état stable, traitement poursuivi, "
                                "contrôle programmé.",
                "prochaine_visite": debut + timedelta(days=rng.choice([30, 60, 90])),
            })
            # facture du rendez-vous terminé
            factures += 1
            emission = debut.date()
            cur.execute("""INSERT INTO factures(numero,patient_id,rdv_id,
                           date_emission,date_echeance,statut)
                           VALUES (%s,%s,%s,%s,%s,'impayee')
                           RETURNING facture_id""",
                        (f"FAC-{annee}-{factures:05d}", pid, rdv_id,
                         emission, emission + timedelta(days=30)))
            fid = cur.fetchone()["facture_id"]
            total = 0
            for libelle_p, prix in rng.sample(PRESTATIONS, rng.randint(1, 3)):
                cur.execute("""INSERT INTO lignes_facture(facture_id,
                               libelle,quantite,prix_unitaire)
                               VALUES (%s,%s,1,%s)
                               ON CONFLICT (facture_id,libelle) DO NOTHING""",
                            (fid, libelle_p, prix))
                total += prix
            sort = rng.choices(["payee", "partielle", "impayee"],
                               weights=[60, 15, 25])[0]
            if sort in ("payee", "partielle"):
                montant = total if sort == "payee" else round(total * 0.5, 2)
                cur.execute("""INSERT INTO paiements(facture_id,montant,
                               mode,paye_le) VALUES (%s,%s,%s,%s)""",
                            (fid, montant,
                             rng.choice(["especes", "carte", "virement",
                                         "assurance"]),
                             debut + timedelta(days=rng.randint(0, 20))))
            cur.execute("UPDATE factures SET statut=%s WHERE facture_id=%s",
                        (sort, fid))
    conn.commit()
    if consultations:
        mongo.consultations.insert_many(consultations)

    print(f"OK : {len(SERVICES)} services, {len(medecins)} médecins, "
          f"{len(patients)} patients + dossiers Mongo, {args.rdv} RDV, "
          f"{len(consultations)} consultations, {factures} factures.")
    print("Comptes démo : admin/admin123, medecin/medecin123, "
          "secretaire/secretaire123, facturation/facturation123")
    conn.close()


if __name__ == "__main__":
    main()
