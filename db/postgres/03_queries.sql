-- ============================================================
-- Requêtes SQL demandées (+ requêtes utiles du projet)
-- Paramètres : $1, $2... (psycopg2 : %s)
-- ============================================================

-- Q1. Planning d'un médecin sur une journée
SELECT r.debut, r.fin, r.motif, r.statut,
       p.numero_dossier, p.nom, p.prenom, s.nom AS service
FROM rendez_vous r
JOIN patients p ON p.patient_id = r.patient_id
JOIN services s ON s.service_id = r.service_id
WHERE r.medecin_id = $1
  AND r.debut >= $2::date
  AND r.debut <  $2::date + INTERVAL '1 day'
  AND r.statut IN ('planifie','confirme','termine')
ORDER BY r.debut;

-- Q2. Factures impayées (avec retard en jours), plus anciennes d'abord
SELECT v.numero, p.numero_dossier, p.nom, p.prenom,
       v.date_emission, v.date_echeance, v.total, v.total_paye,
       v.reste_a_payer,
       GREATEST(CURRENT_DATE - v.date_echeance, 0) AS jours_retard
FROM v_factures_solde v
JOIN patients p ON p.patient_id = v.patient_id
WHERE v.statut IN ('impayee','partielle') AND v.reste_a_payer > 0
ORDER BY v.date_echeance;

-- Q3. Historique administratif d'un patient (partie relationnelle)
SELECT r.debut, r.motif, r.statut, m.nom AS medecin, s.nom AS service
FROM rendez_vous r
JOIN medecins m ON m.medecin_id = r.medecin_id
JOIN services s ON s.service_id = r.service_id
WHERE r.patient_id = $1
ORDER BY r.debut DESC;

-- Q4. Charge des médecins sur 30 jours (nombre de rendez-vous terminés)
SELECT m.matricule, m.nom, m.prenom, s.nom AS service,
       COUNT(*) AS rdv_termines
FROM rendez_vous r
JOIN medecins m ON m.medecin_id = r.medecin_id
JOIN services s ON s.service_id = r.service_id
WHERE r.statut = 'termine' AND r.debut >= now() - INTERVAL '30 days'
GROUP BY m.matricule, m.nom, m.prenom, s.nom
ORDER BY rdv_termines DESC;

-- Q5. Recettes encaissées par mois et mode de paiement
SELECT date_trunc('month', paye_le) AS mois, mode, SUM(montant) AS total
FROM paiements
GROUP BY mois, mode
ORDER BY mois DESC, mode;

-- Q6. Contrôle de cohérence : patients sans événement de synchro terminé
SELECT p.patient_id, p.numero_dossier, e.statut, e.tentatives, e.derniere_erreur
FROM patients p
LEFT JOIN evenements_sync e
       ON e.patient_id = p.patient_id
      AND e.type_evenement = 'creation_dossier'
WHERE e.evenement_id IS NULL OR e.statut <> 'termine';
