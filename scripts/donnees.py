"""Catalogues réalistes (Maroc) pour la génération de données.
Aucune donnée réelle : noms, CIN et dossiers sont fictifs."""

SERVICES = [
    ("CARDIO", "Cardiologie", "Bâtiment A", "0522-100-101"),
    ("PEDIA", "Pédiatrie", "Bâtiment B", "0522-100-102"),
    ("NEURO", "Neurologie", "Bâtiment A", "0522-100-103"),
    ("ORTHO", "Orthopédie", "Bâtiment C", "0522-100-104"),
    ("GYNECO", "Gynécologie", "Bâtiment B", "0522-100-105"),
    ("DERMA", "Dermatologie", "Bâtiment C", "0522-100-106"),
    ("OPHTA", "Ophtalmologie", "Bâtiment C", "0522-100-107"),
    ("URGENCES", "Urgences", "Bâtiment D", "0522-100-108"),
]

PRENOMS_M = ["Youssef", "Omar", "Mehdi", "Karim", "Hamza", "Soufiane",
             "Amine", "Reda", "Anas", "Bilal", "Idriss", "Nabil"]
PRENOMS_F = ["Sara", "Fatima Zahra", "Khadija", "Salma", "Imane", "Nadia",
             "Meryem", "Zineb", "Hajar", "Lina", "Chaimae", "Sanaa"]
NOMS = ["Alaoui", "Benali", "El Amrani", "Haddad", "Berrada", "Tazi",
        "El Fassi", "Benjelloun", "Cherkaoui", "Idrissi", "Mansouri",
        "Ouazzani", "Rami", "Sefrioui", "Ziani", "Bennis", "El Khoury",
        "Naciri", "Ben Omar", "El Hajji"]
VILLES = ["Casablanca", "Rabat", "Marrakech", "Agadir", "Tanger", "Fès",
          "Meknès", "Oujda", "Kénitra", "Tétouan"]
GROUPES = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
ALLERGIES = ["Pénicilline", "Pollen", "Acariens", "Latex", "Arachides",
             "Sulfamides", "Iode"]
ANTECEDENTS = ["Hypertension artérielle", "Diabète type 2", "Asthme",
               "Appendicectomie", "Fracture du radius", "Hypothyroïdie"]

# Par service : diagnostics (CIM-10, libellé), médicaments, examens,
# constantes spécifiques -> structure variable selon le service.
CATALOGUE = {
    "CARDIO": {
        "diagnostics": [("I10", "Hypertension artérielle essentielle"),
                        ("I25.1", "Cardiopathie ischémique"),
                        ("I48", "Fibrillation auriculaire"),
                        ("E78.5", "Hyperlipidémie")],
        "medicaments": [("Amlodipine", "5 mg"), ("Atorvastatine", "20 mg"),
                        ("Bisoprolol", "5 mg"), ("Aspirine", "100 mg")],
        "examens": ["ECG", "Échocardiographie", "Bilan lipidique",
                    "Holter tensionnel"],
        "constantes": ["tension_sys", "tension_dia", "frequence_cardiaque"]},
    "PEDIA": {
        "diagnostics": [("J06.9", "Infection respiratoire aiguë"),
                        ("A09", "Gastro-entérite infectieuse"),
                        ("J45.9", "Asthme"),
                        ("H66.9", "Otite moyenne")],
        "medicaments": [("Paracétamol", "250 mg"), ("Amoxicilline", "500 mg"),
                        ("Salbutamol", "100 µg")],
        "examens": ["Bilan sanguin", "Radio thorax", "CRP"],
        "constantes": ["poids_kg", "temperature", "taille_cm"]},
    "NEURO": {
        "diagnostics": [("G43.9", "Migraine"),
                        ("G40.9", "Épilepsie"),
                        ("G20", "Maladie de Parkinson"),
                        ("R51", "Céphalées")],
        "medicaments": [("Sumatriptan", "50 mg"), ("Lévétiracétam", "500 mg"),
                        ("Paracétamol", "1 g")],
        "examens": ["IRM cérébrale", "EEG", "Scanner cérébral"],
        "constantes": ["score_glasgow", "tension_sys"]},
    "ORTHO": {
        "diagnostics": [("M54.5", "Lombalgie"),
                        ("S72.0", "Fracture du col du fémur"),
                        ("M17.9", "Gonarthrose"),
                        ("S83.5", "Entorse du genou")],
        "medicaments": [("Ibuprofène", "400 mg"), ("Paracétamol", "1 g"),
                        ("Diclofénac gel", "1 %")],
        "examens": ["Radio genou", "IRM lombaire", "Scanner hanche"],
        "constantes": ["douleur_eva", "mobilite"]},
    "GYNECO": {
        "diagnostics": [("N91.2", "Aménorrhée"),
                        ("D25.9", "Fibrome utérin"),
                        ("O20.0", "Menace d'avortement"),
                        ("N76.0", "Vaginite aiguë")],
        "medicaments": [("Acide folique", "5 mg"), ("Fer", "80 mg"),
                        ("Progestérone", "200 mg")],
        "examens": ["Échographie pelvienne", "Frottis", "Bêta-hCG"],
        "constantes": ["semaine_grossesse", "tension_sys"]},
    "DERMA": {
        "diagnostics": [("L30.9", "Dermatite"),
                        ("L70.0", "Acné vulgaire"),
                        ("B35.9", "Mycose cutanée"),
                        ("L40.9", "Psoriasis")],
        "medicaments": [("Bétaméthasone crème", "0,1 %"),
                        ("Éconazole crème", "1 %"),
                        ("Doxycycline", "100 mg")],
        "examens": ["Dermoscopie", "Prélèvement mycologique"],
        "constantes": ["surface_atteinte_pct"]},
    "OPHTA": {
        "diagnostics": [("H52.1", "Myopie"),
                        ("H25.9", "Cataracte sénile"),
                        ("H40.9", "Glaucome"),
                        ("H10.9", "Conjonctivite")],
        "medicaments": [("Timolol collyre", "0,5 %"),
                        ("Larmes artificielles", "0,3 %")],
        "examens": ["Fond d'œil", "Tonométrie", "Champ visuel"],
        "constantes": ["acuite_visuelle", "pression_oculaire"]},
    "URGENCES": {
        "diagnostics": [("R10.4", "Douleur abdominale"),
                        ("R07.4", "Douleur thoracique"),
                        ("S06.0", "Commotion cérébrale"),
                        ("E11.9", "Diabète type 2")],
        "medicaments": [("Metformine", "850 mg"), ("Paracétamol", "1 g"),
                        ("Oméprazole", "20 mg")],
        "examens": ["Bilan sanguin", "Scanner abdominal", "ECG",
                    "Glycémie capillaire"],
        "constantes": ["temperature", "saturation_o2", "glycemie"]},
}

# Traitement transversal suivi dans les agrégations : le diabète
# apparaît aussi en CARDIO/URGENCES via Metformine.
MOTIFS = ["Consultation de suivi", "Première consultation", "Contrôle",
          "Douleurs persistantes", "Renouvellement d'ordonnance",
          "Résultats d'examens", "Urgence relative"]
PRESTATIONS = [("Consultation spécialisée", 300), ("Consultation générale", 200),
               ("Échographie", 450), ("Bilan sanguin", 250),
               ("Radiographie", 200), ("ECG", 150), ("IRM", 1800),
               ("Scanner", 900)]
