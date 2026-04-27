from sqlalchemy import text
 
# ──────────────────────────────────────────────────────────────────────────────
# HELPER : paramètres communs à toutes les requêtes
# ──────────────────────────────────────────────────────────────────────────────
 
def _base_params(d: str, f: str, ctx: dict, periodecode: str) -> dict:
    """Dictionnaire de paramètres liés communs à toutes les requêtes."""
    return {
        "debut":        d,
        "fin":          f,
        "periodecode":  periodecode,
        "mois_annee":   periodecode,  # Alias pour compatibilité avec les SQL existants
        "nom_region":   ctx["nom_region"],
        "nom_district": ctx["nom_district"],
        "nom_site":     ctx["nom_site"],
        "location_id":  ctx["location_id"],
    }
# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 1 : Patients en soins au cours du mois
# ══════════════════════════════════════════════════════════════════════════════
def q_patientensoins(d, f, ctx, mois_annee):
    sql = text("""SELECT
              :nom_region   AS Region,
              :nom_district AS District,
              :nom_site    AS Site,
              I.patient_id, 
              Identifiant,Upid,
              Naissance,
              Age,
              Sexe,
              I.DateAdmission,
              NULL AS DateEnrolementSoinVIH,
              DateTest,
              V.DateDerniereVisite,
              Poids, Taille,
              RDV.DateProchainRDV,
              DateARV DateInitiation,
              SARV.StatutARV,
              MotifArretARV,
              DateDerniereDispensation,
              DateRuptureMedicament,
              RegimePrescrit,
              RegimeDispensation,
              NJTTT.nbreJourTTT,
              CTX.SousCTX,
              nbreJourCTX, MotifArretCTX,
              EN.EtatNutritionnel,
              hr_combined.PopGen as PopHautVulnerable, 
              IF(hr_combined.PopHautRisque1 = 'Autres', CONCAT('Autres: ', hr_combined.PopHautRisque2), hr_combined.PopHautRisque1) TypePopulation,
              IF(S1.cn1 = 1, 'conseils nutritionnels',
                 IF(S2.cn2 = 1,'supl. Micronutriments',
                    IF(S3.cn3 = 1,'Aliment de complément',
                       IF(S4.cn4 =1,'PAS (Produits Alimentaires Spécialisés)',
                          IF(S5.cn5 =1,'Apport en vivre',null))))) AS Soutient ,
              IF(ResultatNutri.resultatNutri =164743, 'Toujours sous traitement',
                 IF(ResultatNutri.resultatNutri =164187,'Guéri',
                    IF(ResultatNutri.resultatNutri =164744,'Echec au Traitement',
                       IF(ResultatNutri.resultatNutri =164745,'Abandon',
                          IF(ResultatNutri.resultatNutri =163581,'Non Applicable',null))))) AS ResultatTraitementNutri,
              IF(SPDP1.spdp1=1 AND SPDP2.spdp2=1 AND SPDP3.spdp3=1 AND SPDP4.spdp4=1 AND SPDP5.spdp5=1 AND SPDP6.spdp6=1 AND SPDP7.spdp7=1 ,'Oui','Non' )
                AS SPDP,
              IF(SPDP1.spdp1=1,'Oui','Non') as prevention ,
              IF(SPDP2.spdp2=1,'Oui','Non') as conseilPrevention ,
              IF(SPDP3.spdp3=1,'Oui','Non') as observance ,
              IF(SPDP4.spdp4=1,'Oui','Non') as rechercheIST ,
              IF(SPDP5.spdp5=1,'Oui','Non') as planiningFamilial ,
              IF(SPDP6.spdp6=1,'Oui','Non') as preservatif ,
              IF(SPDP7.spdp7=1,'Oui','Non') as planReductionRisque ,
              IF(RechercheTB = 1 , 'OUI', 'NON') RechercheActive,
              ResultatRechercheActiveTB,
              DiagnostiqueTB,
              TTTB.StatutTB,
              RTTTB.resultatTraiteTB,
              grossesseEnCours ,
              dateaccouchement, fingrossesse,
              datefingrossesse, Issuegrossesse,
              allaitementEnCours,
              datedebutallait, arretallaitement,
              datearretallaitement,
              LastVIHDate,
              TypeVih,
              LCD4d.LastCD4Date,
              LCD4p.LastCD4Percent,
              LCD4n.LastCD4Number,
              LastCVDate,
              LastCVLog,
              LastCVNumber,
              Date28ApresDerniereVisite,
              Date28JoursApresRDV,
              Date28JoursApresRupture,
              D.nombreJourTTT,
              Rcv,
              StadeCDC, StadeOMS,
              prisecorectARV,
              :location_id as location_id,
              :fin AS periode,
              :mois_annee AS periodecode
            
            FROM
              (SELECT
                 patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
               FROM
                 patient_identifier i, person p
               WHERE
                 p.person_id = i.patient_id AND
                 i.voided = 0 AND preferred = 1
              ) pi

              LEFT JOIN
              (SELECT identifier UPId, patient_id
               FROM patient_identifier 
               WHERE identifier_type =6 and voided=0)
            patient_UPID ON patient_UPID.patient_id = pi.patient_id
            
              INNER JOIN
              (
                SELECT
                  DateAdmission, e.patient_id, encounter_id
                FROM
                  encounter e,
                  (SELECT MAX(encounter_datetime) DateAdmission, patient_id
                  FROM encounter
                  WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin GROUP BY patient_id) FI
                WHERE
                  e.encounter_type = 1
                  AND e.voided = 0
                  AND e.encounter_datetime <= :fin
                  AND FI.DateAdmission = e.encounter_datetime
                  AND FI.patient_id = e.patient_id
                  AND location_id = :location_id
                GROUP BY patient_id
              ) I ON I.patient_id = pi.patient_id
            /* Debut update yakro 17-05-2023*/
            LEFT JOIN
            (
              SELECT encounter_id,
              MAX(CASE WHEN concept_id = 164497 THEN value_text END) as PopHautRisque2,
              MAX(CASE WHEN concept_id = 160581 THEN CASE WHEN value_coded = 1066 THEN 'POP GENERALE' WHEN value_coded = 160578 THEN 'HSH' WHEN value_coded = 160579 THEN 'PS' WHEN value_coded = 105 THEN 'UD' WHEN value_coded = 164770 THEN 'Population Carcerale' WHEN value_coded = 164052 THEN 'Autres' END END) as PopHautRisque1,
              MAX(CASE WHEN concept_id = 165013 THEN CASE WHEN value_coded = 1066 THEN 'NON' WHEN value_coded = 1065 THEN 'OUI' END END) as PopGen
              FROM obs WHERE voided = 0 AND concept_id IN (164497,160581,165013)
              GROUP BY encounter_id
            ) hr_combined ON hr_combined.encounter_id = I.encounter_id
            
              LEFT JOIN
              (
                SELECT
                  encounter_id, E.patient_id, ADDDATE(encounter_datetime, INTERVAL 28 DAY) Date28ApresDerniereVisite, DateDerniereVisite
                FROM
                  encounter E,
                  (SELECT
                     patient_id, MAX(encounter_datetime) DateDerniereVisite FROM
                     encounter WHERE encounter_datetime <= :fin AND encounter_type = 2 AND location_id = :location_id AND voided = 0 GROUP BY patient_id) LE
                WHERE E.patient_id = LE.patient_id AND E.encounter_datetime = LE.DateDerniereVisite AND E.encounter_type = 2 AND E.voided = 0
              ) V ON pi.patient_id = V.patient_id
            
              LEFT JOIN (
                          SELECT c.name RegimePrescrit, encounter_id FROM obs o LEFT JOIN concept_name c
                              ON c.concept_id = o.value_coded   WHERE o.concept_id = 162240  AND c.locale_preferred = 1 AND o.voided = 0) R
                ON R.encounter_id = V.encounter_id
                          LEFT JOIN (SELECT value_datetime DateProchainRDV, encounter_id, ADDDATE(value_datetime, INTERVAL 28 DAY) Date28JoursApresRDV FROM obs WHERE concept_id = 5096) RDV
                ON RDV.encounter_id = V.encounter_id
                          LEFT JOIN (SELECT value_numeric nbreJourTTT, encounter_id FROM obs WHERE concept_id = 164590 AND voided = 0) NJTTT
                ON NJTTT.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn1, encounter_id FROM obs WHERE concept_id = 164593 AND voided = 0) S1
                ON S1.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn2, encounter_id FROM obs WHERE concept_id = 164393 AND voided = 0) S2
                ON S2.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn3, encounter_id FROM obs WHERE concept_id = 164018 AND voided = 0) S3
                ON S3.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn4, encounter_id FROM obs WHERE concept_id = 164019 AND voided = 0) S4
                ON S4.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn5, encounter_id FROM obs WHERE concept_id = 164034 AND voided = 0) S5
                ON S5.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT value_coded resultatNutri, encounter_id FROM obs WHERE concept_id = 164769 AND voided = 0) ResultatNutri
                ON ResultatNutri.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp1, encounter_id FROM obs WHERE concept_id = 164308 AND voided = 0) SPDP1
                ON SPDP1.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp2, encounter_id FROM obs WHERE concept_id = 164076 AND voided = 0) SPDP2
                ON SPDP2.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp3, encounter_id FROM obs WHERE concept_id = 164541 AND voided = 0) SPDP3
                ON SPDP3.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp4, encounter_id FROM obs WHERE concept_id = 164353 AND voided = 0) SPDP4
                ON SPDP4.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp5, encounter_id FROM obs WHERE concept_id = 1382 AND voided = 0) SPDP5
                ON SPDP5.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp6, encounter_id FROM obs WHERE concept_id = 164306 AND voided = 0) SPDP6
                ON SPDP6.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp7, encounter_id FROM obs WHERE concept_id = 164312 AND voided = 0) SPDP7
                ON SPDP7.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 1256, 'Début',
                                   IF(value_coded = 1257, 'En cours',
                                      IF(value_coded = 1260, 'Arrêt Traitement',
                                         IF(value_coded = 1259, 'Modification',
                                            IF(value_coded = 1107, 'Aucun',
                                               IF(value_coded = 160121, 'Reprise', NULL)))))) StatutARV, encounter_id FROM obs WHERE concept_id = 1255) SARV
                ON SARV.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 164506, 'Aucun',
                                   IF(value_coded  = 164508, 'Début',
                                      IF( value_coded = 164507, 'En cours',
                                          IF(value_coded = 164509, 'Arrêt de Traitement', NULL)))) SousCTX, encounter_id FROM obs WHERE concept_id IN (164773,164505)) CTX
                ON CTX.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 164168, 'Pas évaluation',
                                   IF(value_coded = 164166, 'Normal',
                                      IF(value_coded = 164163, 'Malnutrition modérée',
                                         IF(value_coded = 164165, 'Malnutrition Sévère sans complication',
                                            IF(value_coded = 164164, 'Malnutrition Sévère avec Complication',
                                               IF(value_coded = 164167, 'Obésité', NULL)))))) EtatNutritionnel, encounter_id FROM obs WHERE concept_id = 164162) EN
                ON EN.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT encounter_id, IF(value_numeric IS NULL, value_coded, value_numeric) RechercheTB FROM obs WHERE concept_id IN (1660, 1487, 133027, 140936, 1494, 124068, 164725) AND voided = 0 /*GROUP BY person_id*/) RTB
                ON RTB.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 1660, 'Non suspect TB',
                                   IF(value_coded = 164754, 'Exposé et non présumé',
                                      IF(value_coded = 162886, 'Présumé TB et référé (ou échantillon convoyé au laboratoire)', NULL))) ResultatRechercheActiveTB, encounter_id FROM obs WHERE concept_id = 160108 AND voided = 0) RRA
                ON RRA.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 164761, 'Pas de TB',
                                   IF(value_coded IN (164762, 1661), 'TB Diagnostiquée', NULL)) DiagnostiqueTB, encounter_id
                         FROM obs WHERE concept_id IN (164772, 160108) AND voided = 0) DTB
                ON DTB.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 164363, 'Sans TTT',
                                   IF(value_coded = 164147, 'Début TTT',
                                      IF(value_coded = 164431, 'En cours TTT',
                                         IF(value_coded = 164729, 'Chimio Prophylaxie INH', NULL)))) StatutTB, encounter_id FROM obs WHERE concept_id = 164430 AND voided = 0) TTTB
                ON TTTB.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 164187, 'Guéri',
                                   IF(value_coded = 164249, 'Non guéri',
                                      IF(value_coded = 164048, 'Arrêt du traitement anti tuberculeux',
                                         IF(value_coded = 164052, 'Autres', NULL)))) resultatTraiteTB, encounter_id FROM obs WHERE concept_id = 164430 AND voided = 0) RTTTB
                ON RTTTB.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                   IF(value_coded = 1066, 'Non',NULL)) grossesseEnCours, encounter_id FROM obs WHERE concept_id = 5272 AND voided = 0) Gross
                ON Gross.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                   IF(value_coded = 1066, 'Non',NULL)) allaitementEnCours, encounter_id FROM obs WHERE concept_id = 164764 AND voided = 0) Allaitement ON Allaitement.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT value_datetime DateTest, person_id FROM obs o WHERE o.concept_id = 160554 AND location_id = :location_id AND voided = 0 GROUP BY person_id) DTest
                ON DTest.person_id = pi.patient_id
            
              LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastCD4Date
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 730 AND encounter_type = 8 AND encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) LCD4d
                ON LCD4d.person_id = V.patient_id
            
              LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastVIHDate
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 163623 AND encounter_type = 8 AND encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) VIHd
                ON VIHd.person_id = V.patient_id
            
            
            LEFT JOIN
            (
              SELECT o.person_id, encounter_datetime, patient_id,
              IF(value_coded = 164453, 'Non précisé',
                 IF(value_coded = 164452, 'VIH 1 + 2',
                   IF(value_coded = 164450, 'VIH 1',
                      IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVih
            FROM
            encounter e, obs o
            WHERE e.encounter_id = o.encounter_id and encounter_type = 8 AND encounter_datetime <= :fin and o.concept_id = 163623 and o.voided=0
            )BioTypeVih ON BioTypeVih.person_id = VIHd.person_id and BioTypeVih.encounter_datetime = VIHd.LastVIHDate
            /*Fin Ajout TypeVih DERICK */
            
              LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCD4Percent, encounter_datetime
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 730 AND encounter_type = 8 AND e.voided = 0) LCD4p
                ON LCD4p.person_id = LCD4d.person_id AND LCD4p.encounter_datetime = LCD4d.LastCD4Date
            
              LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCD4Number
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 5497 AND encounter_type = 8) LCD4n
                ON LCD4n.encounter_id = LCD4p.encounter_id
            
              LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastCVDate
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                       concept_id = 164596 AND encounter_type = 8 AND encounter_datetime <= :fin  AND e.location_id = :location_id GROUP BY person_id) LCVd
                ON LCVd.person_id = V.patient_id
              LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCVLog, encounter_datetime
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 164596 AND encounter_type = 8) LCVl
                ON LCVl.person_id = LCVd.person_id AND LCVl.encounter_datetime = LCVd.LastCVDate
              LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCVNumber
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 856 AND encounter_type = 8) LCVc
                ON LCVc.encounter_id = LCVl.encounter_id
            
              LEFT JOIN
              (
                SELECT
                  DateDerniereDispensation,
                  MD.person_id,
                  nombreJourTTT,
                  RegimeDispensation,
                  DateRuptureARV DateRuptureMedicament,
                  ADDDATE(DateRuptureARV, INTERVAL 28 DAY) Date28JoursApresRupture
                FROM
                  (SELECT
                      MAX(obs_datetime) DateDernierRegime, person_id
                    FROM obs
                    WHERE obs_datetime <= :fin AND concept_id = 165033 AND voided = 0 GROUP BY person_id) MR
                  LEFT JOIN 
                  (
                    SELECT
                      value_datetime DateDerniereDispensation, person_id
                    FROM obs
                    WHERE concept_id = 165010 AND voided = 0
                  ) MD ON MR.person_id = MD.person_id AND MR.DateDernierRegime = MD.DateDerniereDispensation
                  LEFT JOIN
                  (
                    SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0
                  ) J ON J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
                  
                LEFT JOIN
                      (
                        SELECT person_id, value_datetime DateRuptureARV, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0
                      ) JD ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
                  LEFT JOIN
                          (
                            SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                              (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                              (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                            WHERE
                              c.concept_id = o.value_coded
                          ) R
                      ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id
              ) D ON D.person_id = pi.patient_id
            
              LEFT JOIN
              (
                SELECT value_datetime DateARV, person_id
                FROM obs o, encounter e
                WHERE
                  o.encounter_id = e.encounter_id AND value_datetime <= :fin
                  AND concept_id IN (164588, 165032, 159599)
                  AND encounter_type = 1 AND o.voided = 0
                  AND e.location_id = :location_id
                GROUP BY person_id
              ) IARV ON IARV.person_id = pi.patient_id
              
               LEFT JOIN (SELECT value_datetime Rcv, encounter_id FROM obs WHERE concept_id = 165282 AND voided = 0) RDVCV
                ON RDVCV.encounter_id = V.encounter_id

              LEFT JOIN
              (
                SELECT encounter_id, value_numeric Poids
                FROM obs
                WHERE concept_id = 5089 AND voided = 0
              ) PoidsDerniereVisite
                ON PoidsDerniereVisite.encounter_id = V.encounter_id

             LEFT JOIN
              (
                SELECT encounter_id, value_numeric Taille
                FROM obs
                WHERE concept_id = 5090 AND voided = 0
              ) TailleDerniereVisite
                ON TailleDerniereVisite.encounter_id = V.encounter_id

              LEFT JOIN
                (
                  SELECT IF(value_coded = 1204, '1',
                            IF(value_coded = 1205, '2',
                              IF(value_coded = 1206, '3',
                                  IF(value_coded = 1207, '4',NULL)))) StadeOMS, encounter_id FROM obs WHERE concept_id = 164487 AND voided = 0
                ) SOMS ON SOMS.encounter_id = V.encounter_id
               
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1201, 'A',
                            IF(value_coded = 1202, 'B',
                              IF(value_coded = 1203, 'C',
                                  IF(value_coded = 164567, 'N',NULL)))) StadeCDC, encounter_id FROM obs WHERE concept_id = 1209 AND voided = 0
                ) SCDC ON SCDC.encounter_id = V.encounter_id

              LEFT JOIN (SELECT value_numeric nbreJourCTX, encounter_id FROM obs WHERE concept_id = 164578 AND voided = 0) NJCTX
                ON NJCTX.encounter_id = V.encounter_id

              LEFT JOIN
                (
                  SELECT IF(value_coded = 121629, 'Anémie',
                            IF(value_coded = 6012, 'Allergie',
                              IF(value_coded = 133069, 'Neutropaenia',
                                  IF(value_coded = 164511, 'Autre',NULL)))) MotifArretCTX, encounter_id FROM obs WHERE concept_id = 164510 AND voided = 0
                ) CTXMOTIF ON CTXMOTIF.encounter_id = V.encounter_id

              LEFT JOIN (SELECT value_datetime dateaccouchement, encounter_id FROM obs WHERE concept_id = 5596 AND voided = 0) DA
                ON DA.encounter_id = V.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) fingrossesse, encounter_id FROM obs WHERE concept_id = 164518 AND voided = 0) FG
                ON FG.encounter_id = V.encounter_id
              LEFT JOIN (SELECT value_datetime datefingrossesse, encounter_id FROM obs WHERE concept_id = 1596 AND voided = 0) DFG
                ON DFG.encounter_id = V.encounter_id
               LEFT JOIN
                (
                  SELECT IF(value_coded = 159896, 'IVG',
                            IF(value_coded = 126127, 'Fausse couche',
                              IF(value_coded = 151849, 'Accouchement',NULL))) Issuegrossesse, encounter_id FROM obs WHERE concept_id = 161033 AND voided = 0
                ) IG ON IG.encounter_id = V.encounter_id

              LEFT JOIN (SELECT value_datetime datedebutallait, encounter_id FROM obs WHERE concept_id = 164766 AND voided = 0) DDALL
                ON DDALL.encounter_id = V.encounter_id

              LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                   IF(value_coded = 1066, 'Non',NULL)) arretallaitement, encounter_id FROM obs WHERE concept_id = 165050 AND voided = 0) AAll ON AAll.encounter_id = V.encounter_id
              
              LEFT JOIN (SELECT value_datetime datearretallaitement, encounter_id FROM obs WHERE concept_id = 164765 AND voided = 0) DAALL
                ON DAALL.encounter_id = V.encounter_id

              LEFT JOIN
                (
                  SELECT IF(value_coded = 102, 'toxicité',
                            IF(value_coded = 1754, 'Rupture de stock de médicaments',
                              IF(value_coded = 159598, 'Echec thérapeutique',
                                  IF(value_coded = 5622, 'Autre',NULL)))) MotifArretARV, encounter_id FROM obs WHERE concept_id = 1252 AND voided = 0
                ) ARVMOTIF ON ARVMOTIF.encounter_id = V.encounter_id

              LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                   IF(value_coded = 1066, 'Non',NULL)) prisecorectARV, encounter_id FROM obs WHERE concept_id = 164251 AND voided = 0) PCARV ON PCARV.encounter_id = V.encounter_id

              LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
              LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id) Transf
                ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
            	
            	LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 165068 AND voided = 0 AND location_id = :location_id) Arret
                ON Arret.person_id = pi.patient_id AND (Arret.value_datetime BETWEEN I.DateAdmission AND :fin)
            
            WHERE
              Transf.person_id IS NULL AND Deces.person_id IS NULL and Arret.person_id IS NULL
              AND (
                Date28JoursApresRupture >= :fin
                OR Date28ApresDerniereVisite >= :fin
                OR Date28JoursApresRDV >= :fin
                OR
                (
                  DateAdmission BETWEEN DATE(CONCAT_WS('-', YEAR(:fin), MONTH(:fin), '01')) AND :fin
                )
              )
            GROUP BY pi.patient_id """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 2 : Patients Stable/Non stable au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_patientstable(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                Identifiant, Upid,
                I.DateAdmission,
                Sexe,
                Naissance birthdate,
                Age,
                DateDerniereVisite,
                DateInitiationARV,
                RegimeLigne,
                SousARV,
                IF(DateInitiationARV IS NULL, 'NC',  FLOOR(DATEDIFF(:fin, DateInitiationARV)/30)) Age_ARV_MOIS,
                IF((DATEDIFF(:fin, DateInitiationARV)/30) < 12, 'NON', 'OUI') ARV_Depuis_1Ans,
                RDV.DateProchainRDV,
                TypeVIH,
                AvDateRelease,
                AvDatePrel,
                AvDateRecep,
                AvTypePrel,
                AvDateValT,
                AvantDerniereChargeVirale AvantDerniereCV,
                DateAvantDerniereChargeVirale,
                DateRelease,
                DatePrel,
                DateRecep,
                TypePrel,
                DateValT,
                DerniereChargeVirale,
                DateDerniereCV,
                nombreJourTTT,
                DateDerniereDispensation,
                RegimeDispensation,
                IF(TBDignostique IS NULL AND PathologieAsso IS NULL, 'NON', 'OUI') InfectionsOpportunistes,
                IF(MotifInterrup IS NULL, 'NON', 'OUI') Toxicite,
                IF(Sexe = 'M', 'N/A', IF(Allaitement = 1065, 'OUI', 'NON')) AllaitementEnCours,
                IF(Sexe = 'M', 'N/A', IF( Grossesse = 1065, 'OUI', 'NON')) GrossesseEnCours,
                StatutCTX, StatutMDS, DateDernierPrelev,
               /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
               PopGen as PopHautVulnerable, 
               IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
              /*Fin Revue 17 05 2023 Yakro*/ 
                IF(
                                DateAvantDerniereChargeVirale<>DateDerniereCV
                            AND Date28JoursApresRupture >= :fin
                            AND DateAvantDerniereChargeVirale IS NOT NULL
                            AND DateDerniereCV IS NOT NULL
                            AND AvantDerniereChargeVirale < 1000
                            AND DerniereChargeVirale < 1000
                            AND (TBDignostique IS NULL or TBDignostique ='NON')
                            AND (PathologieAsso IS NULL or PathologieAsso ='NON' )
                            AND (MotifInterrup IS NULL or  MotifInterrup ='NON')
                            AND (Allaitement = 1066 OR Allaitement IS NULL)
                            AND (Grossesse = 1066 OR Grossesse IS NULL)
                            AND ((DATEDIFF(:fin, IF(DateInitiationARV IS NULL, 'NC', DateInitiationARV))/30) > 12)
                            /*AND ((DATEDIFF(:fin, DateDerniereCV)/30) <= 15
                                    )*/,
                                'Stable','Non Stable'
                    )  Statut,
                    :location_id as location_id,
            	      :fin AS periode,
                      :mois_annee AS periodecode
            
            FROM
                (SELECT
                     patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
                 FROM
                     patient_identifier i, person p
                 WHERE
                         p.person_id = i.patient_id AND
                         i.voided = 0 AND preferred = 1
                ) pi
            /* Insertion code UPID au listing */  
              LEFT JOIN
              (SELECT identifier UPId, patient_id
               FROM patient_identifier 
               WHERE identifier_type =6 and voided=0)
            patient_UPID ON patient_UPID.patient_id = pi.patient_id
                            
            /* Fin Insertion code UPID au listing */
            
                   INNER JOIN
                (
                    SELECT
                        DateAdmission, e.patient_id, encounter_id
                    FROM
                        encounter e,
                        (SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin GROUP BY patient_id) FI
                    WHERE
                            e.encounter_type = 1
                      AND e.voided = 0
                      AND e.encounter_datetime <= :fin
                      AND FI.DateAdmission = e.encounter_datetime
                      AND FI.patient_id = e.patient_id
                      AND location_id = :location_id
                    GROUP BY patient_id
                ) I ON I.patient_id = pi.patient_id
            
                    LEFT JOIN
                (
                    SELECT
                        encounter_id, E.patient_id, DateDerniereVisite, ADDDATE(DateDerniereVisite, INTERVAL 28 DAY) Date28JoursApresDerniereVisite
                    FROM
                        (SELECT encounter_id, patient_id, encounter_datetime FROM encounter WHERE encounter_type = 2 AND voided = 0 AND encounter_datetime <= :fin) E,
                        (
                            SELECT
                                patient_id, MAX(encounter_datetime) DateDerniereVisite
                            FROM encounter
                            WHERE
                                    encounter_datetime <= :fin AND encounter_type = 2 AND location_id = :location_id AND voided = 0 GROUP BY patient_id
                        ) LE
                    WHERE E.patient_id = LE.patient_id AND E.encounter_datetime = LE.DateDerniereVisite
                ) e ON pi.patient_id = e.patient_id
            
            
            /* update yakro 17-05-2023, Ajout de type de population */
            
            LEFT JOIN (SELECT value_text PopHautRisque, encounter_id FROM obs WHERE concept_id = 164497 and voided = 0) HR2
                 ON HR2.encounter_id= I.encounter_id
              LEFT JOIN
              (
                SELECT
                           IF(value_coded = 160578, 'HSH',
                              IF(value_coded = 1066, 'POP GENERALE',
                                IF(value_coded = 160579, 'PS',
                                   IF(value_coded = 105, 'UD',
            							IF(value_coded = 164770, 'Population Carcerale',
            								IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, encounter_id FROM obs WHERE concept_id = 160581 AND voided = 0
              ) HR1 ON HR1.encounter_id = I.encounter_id
            LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
            					IF(value_coded = 1065, 'OUI', NULL)) PopGen, encounter_id from obs where concept_id = 165013 and voided = 0) HR3
            			ON HR3.encounter_id = I.encounter_id		
            /* Fin update yakro 17-05-2023*/
            
            /* Ajout concept patient stable*/
            
              LEFT JOIN
              (
                SELECT IF(value_coded = 163581, 'N/A', IF(value_coded = 165053, 'Stable', IF(value_coded = 165054, 'Non Stable', NULL))) Statut_Coche, encounter_id FROM obs WHERE concept_id = 165055 AND voided = 0
            	) PS ON PS.encounter_id = e.encounter_id
            
             /*Fin ajout récupération concept patient stable*/
            
            /* Ajout concept Soins différenciés*/
            
              LEFT JOIN
              (
                SELECT IF(value_coded = 163581, 'N/A',IF(value_coded = 165056, 'Dispensation accelerée',IF(value_coded = 165057, 'GAS Patients stables',IF(value_coded = 165058, 'Dispensation 6 Mois ARV',IF(value_coded = 165059, 'Gpe Adhréence communautaire',IF(value_coded = 165060, 'Modèle de distribution communautaire des ARV de proxi',IF(value_coded = 165061, 'Autre modèle', NULL))))))) 
            		StatutMDS, encounter_id FROM obs WHERE concept_id = 165063 AND voided = 0
            	) MSD ON MSD.encounter_id = e.encounter_id
            
             /*Fin ajout récupération concept Soins différenciés*/
            /* Ajout concept Date dernier prélevement*/
            
              LEFT JOIN
              (
                SELECT value_datetime	DateDernierPrelev, encounter_id FROM obs WHERE concept_id = 165052 AND voided = 0
            	) LPrelev ON LPrelev.encounter_id = e.encounter_id
            
             /*Fin ajout récupération concept Date dernier prélevement*/
            
                    LEFT JOIN
                    (
                SELECT
                  MD.person_id,
                  DateDerniereDispensation,
                  nombreJourTTT,
                  RegimeDispensation,
                  DateRuptureARV DateFinTraitement,
                  ADDDATE(DateRuptureARV, INTERVAL 28 DAY) Date28JoursApresRupture
            
                FROM
                  (
                    SELECT
                      MAX(value_datetime) DateDerniereDispensation, person_id
                    FROM obs
                    WHERE value_datetime <= :fin AND concept_id = 165010 AND voided = 0 GROUP BY person_id
                  ) MD
                  LEFT JOIN
                  (
                    SELECT person_id, value_datetime DateRuptureARV, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0
                  ) JD ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
            
                  LEFT JOIN
                  (
                    SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0
                  ) J ON J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
                  LEFT JOIN
                    (
                      SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                        (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                        (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                      WHERE
                        c.concept_id = o.value_coded
                    ) R
                      ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id
              ) D ON D.person_id = pi.patient_id
            
                    LEFT JOIN
                (
                    SELECT value_datetime DateProchainRDV, encounter_id, ADDDATE(value_datetime, INTERVAL 28 DAY) Date28JoursApresRDV FROM obs WHERE concept_id = 5096 AND voided = 0
                ) RDV
                ON RDV.encounter_id = e.encounter_id
            
            /* Debut Modification 29/03/2022 TypeVih KONATE*/
            
              LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastVIHDate
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 163623 AND encounter_type = 8 AND encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) VIHd
                ON VIHd.person_id = I.patient_id
            
            
            LEFT JOIN
            (
              SELECT o.person_id, encounter_datetime, patient_id,
              IF(value_coded = 164453, 'Non précisé',
                 IF(value_coded = 164452, 'VIH 1 + 2',
                   IF(value_coded = 164450, 'VIH 1',
                      IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVih
            FROM
            encounter e, obs o
            WHERE e.encounter_id = o.encounter_id and encounter_type = 8 AND encounter_datetime <= :fin and o.concept_id = 163623 and o.voided=0
            )BioTypeVih ON BioTypeVih.person_id = VIHd.person_id and BioTypeVih.encounter_datetime = VIHd.LastVIHDate
            /*Fin Modification- 30/03/2022 TypeVih KONATE */
            
                    LEFT JOIN
                (
                    SELECT IF(value_coded IN (1256, 1257, 1259), 'OUI',
                              IF(value_coded IN (1107, 160121), 'NON', NULL)) SousARV, encounter_id FROM obs WHERE concept_id = 1255 AND voided = 0
                ) ARV ON ARV.encounter_id = e.encounter_id
            
                    LEFT JOIN(
                    SELECT person_id, encounter_datetime DateDerniereCV, value_numeric DerniereChargeVirale FROM obs o, encounter e
                    WHERE e.encounter_id = o.encounter_id AND encounter_type = 8 AND concept_id = 856 AND e.voided = 0  AND e.location_id = :location_id
                    AND e.encounter_datetime = (SELECT MAX(encounter_datetime) FROM encounter e2, obs o2 WHERE e2.encounter_id = o2.encounter_id AND
                                      encounter_type = 8 AND e2.patient_id = o.person_id AND o2.concept_id = 856 AND o2.voided = 0 AND e2.location_id = o.location_id AND e2.encounter_datetime <= :fin )
                ) DCV ON DCV.person_id = pi.patient_id
            
            LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime DateRelease
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165276 AND o.voided = 0 AND e.voided = 0) Daterel
                ON Daterel.person_id = DCV.person_id AND Daterel.encounter_datetime = DCV.DateDerniereCV
            	
            		LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime DatePrel
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165052 AND o.voided = 0 AND e.voided = 0) Datepre
                ON Datepre.person_id = DCV.person_id AND Datepre.encounter_datetime = DCV.DateDerniereCV
            	
            	LEFT JOIN (SELECT IF(value_coded = 165252, 'Plasma',
                           IF(value_coded = 165251, 'DBS',
                              IF(value_coded = 165279, 'PSC',NULL))) TypePrel, encounter_datetime, person_id
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165253 AND o.voided = 0 AND e.voided = 0) Typp
                 ON Typp.person_id = DCV.person_id AND Typp.encounter_datetime = DCV.DateDerniereCV
            
            	LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime DateRecep
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165284 AND o.voided = 0 AND e.voided = 0) DateRec
                ON DateRec.person_id = DCV.person_id AND DateRec.encounter_datetime = DCV.DateDerniereCV
            
            	LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime DateValT
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165283 AND o.voided = 0 AND e.voided = 0) DateValtec
                ON DateValtec.person_id = DCV.person_id AND DateValtec.encounter_datetime = DCV.DateDerniereCV
            
                    LEFT JOIN(
            		SELECT person_id, encounter_datetime DateAvantDerniereChargeVirale, value_numeric AvantDerniereChargeVirale
                    FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8 AND
                            concept_id = 856 AND e.voided = 0  AND e.location_id = :location_id AND e.encounter_datetime =
                          (SELECT MAX(encounter_datetime) FROM encounter e2, obs o2 WHERE e2.encounter_id = o2.encounter_id AND
                                      encounter_type = 8 AND e2.patient_id = o.person_id AND o2.concept_id = 856 AND o2.voided = 0 AND e2.location_id = o.location_id
                                AND e2.encounter_datetime < (SELECT MAX(encounter_datetime) FROM encounter e3, obs o3
                              WHERE e3.encounter_id = o3.encounter_id AND encounter_type = 8 AND e3.patient_id = o2.person_id AND
                                    o3.concept_id = 856 AND o3.voided = 0 AND e3.location_id = o2.location_id AND e3.encounter_datetime <= :fin ) )
                    GROUP BY person_id
                ) ADCV ON ADCV.person_id = pi.patient_id
            	
            LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime AvDateRelease
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165276 AND o.voided = 0 AND e.voided = 0) AvDaterel
                ON AvDaterel.person_id = ADCV.person_id AND AvDaterel.encounter_datetime = ADCV.DateAvantDerniereChargeVirale
            	
            		LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime AvDatePrel
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165052 AND o.voided = 0 AND e.voided = 0) AvDatepre
                ON AvDatepre.person_id = ADCV.person_id AND AvDatepre.encounter_datetime = ADCV.DateAvantDerniereChargeVirale
            	
            	LEFT JOIN (SELECT IF(value_coded = 165252, 'Plasma',
                           IF(value_coded = 165251, 'DBS',
                              IF(value_coded = 165279, 'PSC',NULL))) AvTypePrel, encounter_datetime, person_id
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165253 AND o.voided = 0 AND e.voided = 0) AvTypp
                 ON AvTypp.person_id = ADCV.person_id AND AvTypp.encounter_datetime = ADCV.DateAvantDerniereChargeVirale
            
            	LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime AvDateRecep
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165284 AND o.voided = 0 AND e.voided = 0) AvDateRec
                ON AvDateRec.person_id = ADCV.person_id AND AvDateRec.encounter_datetime = ADCV.DateAvantDerniereChargeVirale
            
            	LEFT JOIN (SELECT person_id, encounter_datetime, value_datetime AvDateValT
                           FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 165283 AND o.voided = 0 AND e.voided = 0) AvDateValtec
                ON AvDateValtec.person_id = ADCV.person_id AND AvDateValtec.encounter_datetime = ADCV.DateAvantDerniereChargeVirale
            
                    LEFT JOIN
                (
                    SELECT DISTINCT value_coded TBDignostique, encounter_id FROM obs o
                    WHERE
                            concept_id = 164772 AND value_coded = 164762 AND voided = 0 AND location_id = :location_id
                ) TB ON TB.encounter_id = e.encounter_id
            
                    LEFT JOIN
                (
                    SELECT DISTINCT value_text PathologieAsso, encounter_id FROM obs
                    WHERE concept_id = 164733 AND voided = 0 AND location_id = :location_id
                ) PA ON PA.encounter_id = e.encounter_id
            
                    LEFT JOIN
                (
                    SELECT DISTINCT value_coded MotifInterrup, encounter_id FROM obs o
                    WHERE
                            concept_id = 1252 AND value_coded IN (102) AND voided = 0 AND location_id = :location_id
                ) MI ON MI.encounter_id = e.encounter_id
            
                    LEFT JOIN
                (
                    SELECT DISTINCT value_coded Grossesse, encounter_id FROM obs o
                    WHERE
                            concept_id = 5272 AND location_id = :location_id AND voided = 0
                ) G ON G.encounter_id = e.encounter_id
            
                    LEFT JOIN
                (
                    SELECT DISTINCT value_coded Allaitement, encounter_id FROM obs o
                    WHERE
                            concept_id = 164764 AND voided = 0 AND location_id = :location_id
                ) A ON A.encounter_id = e.encounter_id
            
            LEFT JOIN (SELECT IF(value_coded = 164730, 'Ligne 1',
                                   IF(value_coded  = 164732, 'Ligne 2',
                                         IF(value_coded = 164734, 'Ligne 3', NULL))) RegimeLigne, encounter_id FROM obs WHERE concept_id = 164767 and voided = 0) Ligne
                ON Ligne.encounter_id = e.encounter_id
            	
                    LEFT JOIN
                (
                    SELECT person_id, value_datetime DateInitiationARV
                    FROM obs o, encounter e
                    WHERE o.encounter_id = e.encounter_id
                      AND concept_id IN (164588,159599,165032)
                      AND encounter_type = 1 AND e.voided = 0 AND value_datetime <= :fin
                      AND o.voided = 0  AND o.location_id = :location_id
                    GROUP BY person_id
                ) IARV ON IARV.person_id = pi.patient_id
            
                    LEFT JOIN
                (
                    SELECT IF(value_coded = 164506, 'Sans traitement CTX',
                              IF(value_coded = 164508, 'Début ou reprise',
                                 IF(value_coded = 164507, 'En cours', NULL))) StatutCTX , encounter_id FROM obs WHERE concept_id IN (164773,164505) AND voided = 0
                ) CTX
                ON CTX.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
              LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 163511 AND value_datetime <= :fin AND voided = 0) Negatif ON Negatif.person_id = pi.patient_id
              LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id) Transf
                ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
              LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 165068 AND voided = 0 AND location_id = :location_id) Arret
                ON Arret.person_id = pi.patient_id AND (Arret.value_datetime BETWEEN I.DateAdmission AND :fin)
            
            WHERE
              Transf.person_id IS NULL AND Deces.person_id IS NULL AND Negatif.person_id IS NULL AND Arret.person_id IS NULL
              AND DateInitiationARV IS NOT NULL
              AND (
                Date28JoursApresRupture >= :fin OR Date28JoursApresRDV >= :fin/*OR
                        Date28JoursApresDerniereVisite >= :fin OR
                        Date28JoursApresRDV >= :fin*/
              )
            GROUP BY pi.patient_id """)
    return sql, _base_params(d, f, ctx, mois_annee)   


# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 3 : File active au cours du mois
# ══════════════════════════════════════════════════════════════════════════════ 

def q_fileactive(d, f, ctx, mois_annee):
    sql = text("""SELECT
              :nom_region   AS Region,
              :nom_district AS District,
              :nom_site    AS Site,
              I.patient_id,
              Identifiant,
              UPID,
              I.DateAdmission,
              NULL DateEnrolementSoin,
              Sexe,
              Naissance,
              Age,
              LastVIHDate,
              TypeVih,
              V.DateDerniereVisite DateDernierePrescription,
              D.DateDerniereDispensation,
              D.nombreJourTTT NbreJourTraitement,
              DernierRegimePrescrit,
              RegimeDispensation DernierRegimeDispense,
              DateARV DateInitiation,
              DateFinTraitement,
              StatutCTX,  DerniereLigneTherapeutique,
              Poids, Taille, SoinsDiff,
               /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
               PopGen as PopHautVulnerable, 
               IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
               :location_id as location_id,
               :fin AS periode,
               :mois_annee AS periodecode
            FROM
              (SELECT
                 patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
               FROM
                 patient_identifier i, person p
               WHERE
                 p.person_id = i.patient_id AND
                 i.voided = 0 AND preferred = 1 AND i.identifier_type = 3
              ) pi
              
            /* Insertion code UPID au listing */
              LEFT JOIN
              (
                SELECT
                    identifier UPId, patient_id
                FROM
                     patient_identifier 
                WHERE 
            identifier_type =6 and voided=0 )
            patient_UPID ON patient_UPID.patient_id = pi.patient_id
                            
            /* Fin Insertion code UPID au listing */
            
              INNER JOIN
              (
                SELECT
                  DateAdmission, e.patient_id, encounter_id
                FROM
                  (
                    SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter
                    WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin AND location_id = :location_id GROUP BY patient_id) FI,
                  (SELECT patient_id, encounter_datetime, encounter_id FROM encounter WHERE encounter_type = 1 AND voided = 0 AND location_id = :location_id) e
                WHERE
                  FI.DateAdmission = e.encounter_datetime
                  AND FI.patient_id = e.patient_id
                GROUP BY patient_id
              ) I ON pi.patient_id = I.patient_id
            
            /* update yakro 16-05-2023*/
            
            LEFT JOIN (SELECT value_text PopHautRisque, encounter_id FROM obs WHERE concept_id = 164497 and voided = 0) HR2
                 ON HR2.encounter_id= I.encounter_id
              LEFT JOIN
              (
                SELECT
                           IF(value_coded = 160578, 'HSH',
                              IF(value_coded = 1066, 'POP GENERALE',
                                IF(value_coded = 160579, 'PS',
                                   IF(value_coded = 105, 'UD',
            							IF(value_coded = 164770, 'Population Carcerale',
            								IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, encounter_id FROM obs WHERE concept_id = 160581 AND voided = 0
              ) HR1 ON HR1.encounter_id = I.encounter_id
            LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
            					IF(value_coded = 1065, 'OUI', NULL)) PopGen, encounter_id from obs where concept_id = 165013 and voided = 0) HR3
            			ON HR3.encounter_id = I.encounter_id		
            /* Fin update yakro 16-05-2023*/
            
            
              LEFT JOIN
              (
                SELECT
                  encounter_id, E.patient_id, DateDerniereVisite
                FROM
                  encounter E,
                  (
                    SELECT
                      patient_id, MAX(encounter_datetime) DateDerniereVisite
                    FROM encounter
                    WHERE
                      encounter_datetime <= :fin AND encounter_type = 2 AND location_id = :location_id AND voided = 0 GROUP BY patient_id
                  ) LE
                WHERE E.patient_id = LE.patient_id AND E.encounter_datetime = LE.DateDerniereVisite AND E.encounter_type = 2 AND E.voided = 0
              ) V ON pi.patient_id = V.patient_id
              
              LEFT JOIN
              (
                SELECT
                  DateDerniereDispensation,
                  MD.person_id,
                  nombreJourTTT,
                  RegimeDispensation,
                  DateRuptureARV DateFinTraitement,
                  ADDDATE(DateRuptureARV, INTERVAL 28 DAY) DateXJoursApresRupture
            
            /*début modification 07-07-2021- GNAZERE & BOGUI*/
                FROM
                  (SELECT
                      MAX(obs_datetime) DateDernierRegime, person_id
                    FROM obs
                    WHERE obs_datetime <= :fin AND concept_id = 165033 AND voided = 0 GROUP BY person_id) MR
                  LEFT JOIN 
                  (
                    SELECT
                      value_datetime DateDerniereDispensation, person_id
                    FROM obs
                    WHERE concept_id = 165010 AND voided = 0
                  ) MD ON MR.person_id = MD.person_id AND MR.DateDernierRegime = MD.DateDerniereDispensation
                  LEFT JOIN
                  (
                    SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0
                  ) J ON J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
                  
                 LEFT JOIN
                      (
                        SELECT person_id, value_datetime DateRuptureARV, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0
                      ) JD ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
                  LEFT JOIN
                          (
                            SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                              (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                              (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                            WHERE
                              c.concept_id = o.value_coded
                          ) R
                      ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id
              ) D ON D.person_id = pi.patient_id
            /*Fin Modification
             Debut Ajout ligne thérapeutique DERICK */
              LEFT JOIN
              (
                SELECT encounter_id, value_coded, 
            		IF (value_coded = 164730, "Ligne 1",
                        IF (value_coded = 164732, "Ligne 2",
                            IF (value_coded = 164734, "Ligne 3", ""))) DerniereLigneTherapeutique 
                FROM obs
                WHERE concept_id = 164767 AND voided = 0
              ) LigneTherapeutique
                ON LigneTherapeutique.encounter_id = V.encounter_id
            /* Fin Ajout ligne thérapeutique DERICK */
            
            /* Debut Ajout POIDS DERICK*/
              LEFT JOIN
              (
                SELECT encounter_id, value_numeric Poids
                FROM obs
                WHERE concept_id = 5089 AND voided = 0
              ) PoidsDerniereVisite
                ON PoidsDerniereVisite.encounter_id = V.encounter_id
            /* Fin Ajout POIDS DERICK */

             LEFT JOIN
              (
                SELECT encounter_id, value_numeric Taille
                FROM obs
                WHERE concept_id = 5090 AND voided = 0
              ) TailleDerniereVisite
                ON TailleDerniereVisite.encounter_id = V.encounter_id
            
            /* Debut Modification 29/03/2022 TypeVih KONATE*/
            
              LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastVIHDate
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 163623 AND encounter_type = 8 AND encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) VIHd
                ON VIHd.person_id = V.patient_id
            
            LEFT JOIN
            (
              SELECT o.person_id, encounter_datetime, patient_id,
              IF(value_coded = 164453, 'Non précisé',
                 IF(value_coded = 164452, 'VIH 1 + 2',
                   IF(value_coded = 164450, 'VIH 1',
                      IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVih
            FROM
            encounter e, obs o
            WHERE e.encounter_id = o.encounter_id and encounter_type = 8 AND encounter_datetime <= :fin and o.concept_id = 163623 and o.voided=0
            )BioTypeVih ON BioTypeVih.person_id = VIHd.person_id and BioTypeVih.encounter_datetime = VIHd.LastVIHDate
            /*Fin Modification- 30/03/2022 TypeVih KONATE */
            
            LEFT JOIN
            (
              SELECT max(encounter_datetime), patient_id,
              IF(value_coded = 164450, 'VIH1',
                 IF(value_coded = 164451, 'VIH2',
                   IF(value_coded = 164452, 'VIH1+2', Null))) AdminTypeVih
            FROM
            encounter, obs
            WHERE encounter.encounter_id = obs.encounter_id and encounter_type = 1 AND encounter_datetime<= :fin and obs.concept_id = 163623 and encounter.voided=0
            GROUP BY patient_id
            )AdminLTypeVih ON AdminLTypeVih.patient_id = pi.patient_id
            
            /* Fin  Si pas de bilan avec type de VIH BAKAN*/
            
            LEFT JOIN
              (
                SELECT c.name DernierRegimePrescrit, encounter_id FROM obs o
                  LEFT JOIN concept_name c
                    ON c.concept_id = o.value_coded
                WHERE o.concept_id = 162240 AND o.voided = 0
              ) R
                ON R.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT value_coded, person_id, encounter_id FROM obs WHERE concept_id = 1255 AND voided = 0) TTT
                ON TTT.encounter_id = V.encounter_id
            
              LEFT JOIN (
                          SELECT IF(value_coded = 164506, 'Sans traitement CTX',
                                    IF(value_coded = 164508, 'Début ou reprise',
                                       IF(value_coded = 164507, 'En cours', NULL))) StatutCTX , encounter_id FROM obs WHERE concept_id IN (164773,164505) AND voided = 0
                        ) CTX
                ON CTX.encounter_id = V.encounter_id
              /*-------------------Soins différenciés--------------*/
              LEFT JOIN (
                     SELECT 
                      IF(value_coded = 163581, 'NA',
                       IF(value_coded = 165056, 'Dispensation accélérée des ARV',
                         IF(value_coded = 165057, 'Groupe d auto-support patients stables',
                        IF(value_coded = 165058, 'Dispensation de 6 mois d ARV',
                          IF(value_coded = 165059, 'Groupe d adhérence commnautaire',
                            IF(value_coded = 165060, 'Modèle de distribution communautaire des ARV de proximité',
                              IF(value_coded = 165061, 'Autres Modèle', NULL))))))) SoinsDiff, encounter_id FROM obs WHERE concept_id = 165063 and voided=0
                    ) sdf
                ON sdf.encounter_id = V.encounter_id
              /*-------------------Soins différenciés--------------*/
              
              LEFT JOIN (SELECT IF(value_coded = 1256, 'Début',
                                   IF(value_coded = 1257, 'En cours',
                                      IF(value_coded = 1260, 'Arrêt Traitement',
                                         IF(value_coded = 1259, 'Modification',
                                            IF(value_coded = 1107, 'Aucun',
            									IF(value_coded = 164521, 'Reprise',
            										IF(value_coded = 160121, 'Arrêt Traitement', NULL))))))) StatutARV, encounter_id FROM obs WHERE concept_id = 1255 and voided = 0) SARV
                ON SARV.encounter_id = V.encounter_id
              
            	LEFT JOIN (SELECT value_datetime DateARV, person_id, e.encounter_id FROM obs o, encounter e
                WHERE e.encounter_id = o.encounter_id AND concept_id IN (164588, 165032, 159599) AND o.voided = 0 AND encounter_type = 1 AND value_datetime <= :fin GROUP BY person_id) IARV
                ON IARV.person_id = I.patient_id
            	
              LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
              LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id) Transf
                ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
            LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 165068 AND voided = 0 AND location_id = :location_id) Arret
                ON Arret.person_id = pi.patient_id AND (Arret.value_datetime BETWEEN I.DateAdmission AND :fin)
            
            	LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 163511 AND voided = 0 AND location_id = :location_id) Negatif
                ON Negatif.person_id = pi.patient_id AND (Negatif.value_datetime BETWEEN I.DateAdmission AND :fin)
            																										  
            
            WHERE
              Transf.person_id IS NULL AND Deces.person_id IS NULL and  Arret.person_id IS NULL and  Negatif.person_id IS NULL and DateDerniereDispensation IS NOT NULL
              AND
              (
                (
                  (TTT.value_coded IS NULL OR TTT.value_coded NOT IN (1260,1107))
                  AND (DateDerniereDispensation IS NOT NULL)
                  AND (DateXJoursApresRupture >= :fin)
            	  AND SARV.StatutARV<> 'Aucun' AND SARV.StatutARV<> 'Arrêt Traitement'
            	  AND IARV.DateARV IS NOT NULL
                )
                OR
                (
                  DateDerniereDispensation IS NULL AND DateAdmission BETWEEN DATE(CONCAT_WS('-', YEAR(:fin), MONTH(:fin), '01')) AND :fin
                )
              )
            GROUP BY pi.patient_id """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 4 : Attritions au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_attrition(d, f, ctx, mois_annee):
    sql = text("""SELECT
              *, 
                 IF (Motif like "%%Interruption de TTT%%", DATEDIFF(:fin,DateMotif), NULL) as NbJrRetard
                 
                FROM
                (
                SELECT
                   :nom_region   AS Region,
                   :nom_district AS District,
                   :nom_site    AS Site,
                   pi.identifier AS Identifiant,
                   p.gender,
                   RDV.DateProchainRDV,
                   DateDerniereVisite,
                   nbreJourTTT,
                   DateDerniereDispensation,
                   nombreJourTTT,
                   RegimeDispensation,
                   SiteTransfert,
                   CauseDCD,
                   DateTest,
                   LieuTest,
                   DateInitiationARV,
                   PointEntree,
                   Profession,
                   TypeVIH,
                   LastCD4Date,
                   LastCD4Percent,
                   LastCD4Number,
                   LastCVDate,
                   LastCVNumber,
                   MotifTransfert,
                   StadeCDC,
                    /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
                   PopGen as PopHautVulnerable, 
                   IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
                  /*Fin Revue 17 05 2023 Yakro*/ 
                   IF(TBDignostique = 164762, 'OUI', 'NON') InfectionsOpportunistes,
                   IF(PathologieAsso IS NULL, 'NON', 'OUI') InfectionsOpportunistesO, 
                   AutoTransfert,
                   DateRelleDeces,
                   AcauseD,
                   IF(gender = 'M', 'N/A', IF(Allaitement = 1065, 'OUI', 'NON')) AllaitementEnCours,
                   IF(gender = 'M', 'N/A', IF( Grossesse = 1065, 'OUI', 'NON')) GrossesseEnCours,
                   DateFinTrai AS DateFinTraitement,
                  p.birthdate AS Naissance,
                  FLOOR(DATEDIFF(:fin, p.birthdate)/365) AS age,
                  DateAdmission,
                  RegimePrescrit,
                  NULL AS DateEnrolementSoinVIH,
                  IF(DateDeces IS NOT NULL AND DateDeces BETWEEN :debut AND :fin, 'Décès',
                	IF(DateNegatif IS NOT NULL AND DateNegatif BETWEEN :debut AND :fin, 'Negatif',
                		 IF(DateTransfert IS NOT NULL AND DateTransfert BETWEEN :debut AND :fin, 'Transfert',
                		  IF(DateArret IS NOT NULL AND DateArret BETWEEN :debut AND :fin, 'Arrêt traitement ARV',
                			IF(SousTARV = 'NON' AND IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)) BETWEEN :debut AND :fin, 'Interruption de TTT (Clinique)',
                			   IF(SousTARV = 'OUI' AND DateDerniereDispensation is not null,
                					IF(DateDerniereDispensation > DateDerniereVisite,
                						IF(SousTARV = 'OUI' AND ADDDATE(DateFinTrai, INTERVAL 29 DAY) BETWEEN :debut AND :fin,
                					  'Interruption de TTT (Pharmacie)',
                					  NULL
                						), IF(IF(ADDDATE(DateFinTrai, INTERVAL 29 DAY)>= IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)), ADDDATE(DateFinTrai, INTERVAL 29 DAY), IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY))) BETWEEN :debut AND :fin, 'Interruption de TTT (Pharmacie)', NULL )
                					), IF(IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)) BETWEEN :debut AND :fin, 'Interruption de TTT (Pharmacie)', NULL )
                			   )
                			)
                		  )
                		 )
                	 )
                  ) Motif,
                  IF(ADDDATE(DateFinTrai, INTERVAL 29 DAY)>= IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)), ADDDATE(DateFinTrai, INTERVAL 29 DAY), IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY))) DatePDVCalcule,
                  IF(DateDeces IS NOT NULL AND DateDeces BETWEEN :debut AND :fin, DateDeces,
                	 IF(DateNegatif IS NOT NULL AND DateNegatif BETWEEN :debut AND :fin, DateNegatif,
                		 IF(DateTransfert IS NOT NULL AND DateTransfert BETWEEN :debut AND :fin, DateTransfert,
                		  IF(DateArret IS NOT NULL AND DateArret BETWEEN :debut AND :fin, DateArret,
                			IF(IF(ADDDATE(DateFinTrai, INTERVAL 29 DAY)>= IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)), ADDDATE(DateFinTrai, INTERVAL 29 DAY), IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY))) BETWEEN :debut AND :fin, IF (ADDDATE(DateFinTrai, INTERVAL 29 DAY)>= IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)), ADDDATE(DateFinTrai, INTERVAL 29 DAY), IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>=ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY),ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY))) , NULL )
                		   )
                		  )
                	    )
                  ) DateMotif,
                  
                  DatePerduDeVue,
                  SousTARV,
                  UPID,
                  :location_id as location_id,
                  :fin AS periode,
                  :mois_annee AS periodecode
                
                FROM patient_identifier pi 
                  LEFT JOIN (SELECT * FROM encounter WHERE encounter_type = 2 and voided = 0) e
                	ON pi.patient_id = e.patient_id
                
                /* Insertion code UPID au listing */ 
                  LEFT JOIN
                  (
                  SELECT
                        identifier UPId, patient_id
                  FROM
                        patient_identifier
                  WHERE
                        identifier_type =6 and voided = 0)
                        patient_UPID ON patient_UPID.patient_id = pi.patient_id          
                
                /* Fin Insertion code UPID au listing */
                
                INNER JOIN (SELECT patient_id, MAX(encounter_datetime) DateDerniereVisite FROM
                              encounter WHERE encounter_datetime <= :fin AND encounter_type = 2 and voided = 0 GROUP BY patient_id) V
                ON V.patient_id = e.patient_id AND V.DateDerniereVisite = e.encounter_datetime
                
                LEFT JOIN (SELECT value_numeric nbreJourTTT, encounter_id FROM obs WHERE concept_id = 164590 and voided = 0) NJTTT
                    ON NJTTT.encounter_id = e.encounter_id
                
                LEFT JOIN (SELECT value_datetime DateInitiationARV, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id
                				AND concept_id IN (164588, 165032, 159599) AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) IARV
                    ON IARV.person_id = pi.patient_id
                
                 LEFT JOIN (SELECT value_datetime DateTest, person_id FROM obs o WHERE o.concept_id IN (160554, 164128) and o.voided = 0 GROUP BY person_id) DTest
                    ON DTest.person_id = pi.patient_id
                
                    LEFT JOIN (SELECT value_text LieuTest, person_id FROM obs o WHERE o.concept_id = 164489 and o.voided = 0 GROUP BY person_id) LTest
                    ON LTest.person_id = pi.patient_id
                
                 LEFT JOIN ( SELECT IF(value_coded = 164520, 'CDV',
                              IF(value_coded = 164522, 'PTME',
                                IF(value_coded = 164525, 'CAT/CDT',
                                  IF(value_coded = 164526, 'Medecine',
                                    IF(value_coded = 164527, 'Pédiatrie',
                                      IF(value_coded = 164528, 'IST',
                                        IF(value_coded = 164529, 'Hospitalisation',
                							IF(value_coded = 165214, 'Urgence',
                								IF(value_coded = 165215, 'Nutrition',
                								  IF(value_coded = 164530, 'Auto-Référence',
                									IF(value_coded = 164531, 'OBC',
                									  IF(value_coded = 164532, 'Toxicologie',
                										IF(value_coded = 164533, 'AES',
                											IF(value_coded = 165065, 'Index testing',
                												IF(value_coded = 165066, 'Auto test ',
                													IF(value_coded = 165211, 'Autre Etablissement',
                														IF(value_coded = 165212, 'Reprise après Arrêt volontaire',
                															IF(value_coded = 164052, 'Autre',NULL)))))))))))))))))) PointEntree, person_id FROM obs o WHERE concept_id = 164523 and voided = 0) PE
                    ON PE.person_id = pi.patient_id
                
                /* update yakro 17-05-2023*/
                
                LEFT JOIN (SELECT value_text PopHautRisque, encounter_id, person_id FROM obs WHERE concept_id = 164497 and voided = 0) HR2
                     ON HR2.person_id= pi.patient_id
                  LEFT JOIN
                  (
                    SELECT
                			IF(value_coded = 1066, 'POP GENERALE',
                               IF(value_coded = 160578, 'HSH',
                                    IF(value_coded = 160579, 'PS',
                                       IF(value_coded = 105, 'UD',
                							IF(value_coded = 164770, 'Population Carcerale',
                								IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, encounter_id, person_id FROM obs WHERE concept_id = 160581 AND voided = 0
                  ) HR1 ON HR1.person_id = pi.patient_id
                LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
                					IF(value_coded = 1065, 'OUI', NULL)) PopGen, encounter_id, person_id from obs where concept_id = 165013 and voided = 0) HR3
                			ON HR3.person_id = pi.patient_id		
                /* Fin update yakro 17-05-2023*/
                
                
                LEFT JOIN (SELECT value_text Profession, person_id FROM obs o WHERE o.concept_id = 162904 and o.voided = 0) Prof
                    ON Prof.person_id = pi.patient_id
                
                 LEFT JOIN(SELECT IF(value_coded = 164453, 'Non précisé',
                         IF(value_coded = 164452, 'VIH 1+2',
                            IF(value_coded = 164450, 'VIH 1',
                               IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVIH, o.person_id FROM obs o, (SELECT MAX(obs_datetime) MaxTypeVIHDate, person_id FROM obs WHERE voided = 0 AND concept_id = 163623 GROUP BY person_id) LT
                    WHERE o.concept_id = 163623 AND o.voided = 0 AND o.person_id = LT.person_id AND MaxTypeVIHDate = o.obs_datetime) TV
                    ON TV.person_id = pi.patient_id
                
                LEFT JOIN (SELECT person_id, MAX(encounter_datetime) LastCVDate
                             FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8
                                  AND encounter_datetime <= :fin AND concept_id = 856 and o.voided = 0 GROUP BY person_id) DCV
                    ON pi.patient_id = DCV.person_id
                
                  LEFT JOIN (SELECT person_id, encounter_datetime, value_numeric LastCVNumber
                             FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8 AND concept_id = 856 and o.voided = 0) LCV
                    ON DCV.person_id = LCV.person_id AND LCV.encounter_datetime = DCV.LastCVDate
                	
                 LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastCD4Date
                             FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 730 AND o.voided = 0 AND encounter_type = 8 AND encounter_datetime <= :fin GROUP BY person_id) LCD4d
                    ON LCD4d.person_id = e.patient_id
                  LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCD4Percent, encounter_datetime
                             FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 730 AND o.voided = 0 AND encounter_type = 8) LCD4p
                    ON LCD4p.person_id = LCD4d.person_id AND LCD4p.encounter_datetime = LCD4d.LastCD4Date
                
                  LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCD4Number
                             FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 5497 AND o.voided = 0 AND encounter_type = 8) LCD4n
                    ON LCD4n.encounter_id = LCD4p.encounter_id
                
                
                LEFT JOIN (SELECT IF(value_coded = 1201, 'A',
                              IF(value_coded = 1202, 'B',
                                IF(value_coded = 1203, 'C',
                                  IF(value_coded = 164567, 'N', NULL)))) StadeCDC, value_coded, person_id FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and o.concept_id = 1209 and o.voided = 0) SCDC
                     ON SCDC.person_id = pi.patient_id
                
                LEFT JOIN(SELECT value_coded TBDignostique, encounter_id FROM obs WHERE concept_id = 164772 AND value_coded = 164762 AND voided = 0 AND location_id = :location_id) TB
                    ON TB.encounter_id = e.encounter_id
                
                LEFT JOIN(SELECT value_text PathologieAsso, encounter_id FROM obs WHERE concept_id = 164733 AND voided = 0 AND location_id = :location_id) PA
                    ON PA.encounter_id = e.encounter_id
                	
                  LEFT JOIN person p
                    ON p.person_id = e.patient_id
                  LEFT JOIN (SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter WHERE encounter_type = 1 and voided = 0
                                                                                                           AND encounter_datetime <= :fin GROUP BY patient_id) I
                    ON I.patient_id = pi.patient_id
                  LEFT JOIN (SELECT person_id, value_datetime DateDeces FROM obs WHERE concept_id = 1543 and voided = 0 and (value_datetime BETWEEN :debut AND :fin)) De
                    ON De.person_id = pi.patient_id
                
                  LEFT JOIN (SELECT person_id, value_datetime DateNegatif FROM obs WHERE concept_id = 163511 and voided = 0 and (value_datetime BETWEEN :debut AND :fin)) NE
                    ON NE.person_id = pi.patient_id
                
                  LEFT JOIN (SELECT person_id, value_datetime DateTransfert FROM obs WHERE concept_id = 164595 and voided = 0 and (value_datetime BETWEEN :debut AND :fin)) T
                    ON T.person_id = pi.patient_id
                	
                  LEFT JOIN (SELECT person_id, value_datetime DateArret FROM obs WHERE concept_id = 165068 and voided = 0 and (value_datetime BETWEEN :debut AND :fin)) DateA
                    ON DateA.person_id = pi.patient_id
                
                LEFT JOIN (SELECT person_id, value_text SiteTransfert FROM obs WHERE concept_id = 164665  and voided = 0) SiteT
                    ON (DateTransfert BETWEEN :debut AND :fin) and SiteT.person_id = pi.patient_id
                
                LEFT JOIN (SELECT person_id, value_text MotifTransfert FROM obs WHERE concept_id = 165216  and voided = 0) MotifT
                    ON (DateTransfert BETWEEN :debut AND :fin) and MotifT.person_id = pi.patient_id
                	
                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                       IF(value_coded = 1066, 'Non',NULL)) AutoTransfert, person_id FROM obs WHERE concept_id = 165235 and voided = 0) Auto
                					   ON Auto.person_id = pi.patient_id
                
                LEFT JOIN (SELECT person_id, value_datetime DateRelleDeces FROM obs WHERE concept_id = 165233 and voided = 0 and (value_datetime BETWEEN :debut AND :fin)) DatRelleD
                    ON DatRelleD.person_id = pi.patient_id
                
                LEFT JOIN ( SELECT IF(value_coded = 165229, 'Autres affections ou conditions liées au VIH menant à la mort',
                              IF(value_coded = 165230, 'Autres causes naturelles',
                                IF(value_coded = 165228, 'Autres maladies ou affections parasitaires',
                                  IF(value_coded = 165227, 'Cancer',
                                    IF(value_coded = 165231, 'Causes accidentelles',
                                      IF(value_coded = 165232, 'Causes inconnues',
                                        IF(value_coded = 165226, 'Tuberculose',NULL))))))) AcauseD, person_id FROM obs o WHERE concept_id = 165225 and voided = 0) ACause
                    ON ACause.person_id = pi.patient_id
                
                
                LEFT JOIN (SELECT person_id, value_text CauseDCD FROM obs WHERE concept_id = 162580  and voided = 0) CDCD
                    ON (DateDeces BETWEEN :debut AND :fin) and CDCD.person_id = pi.patient_id
                
                  LEFT JOIN (SELECT person_id, IF(value_coded IN (1256, 1257, 1259, 164521), 'OUI', 'NON') SousTARV, encounter_id  FROM obs WHERE concept_id = 1255 and voided = 0) TTT
                    ON TTT.encounter_id = e.encounter_id
                 LEFT JOIN (SELECT c.name RegimePrescrit, encounter_id FROM obs o LEFT JOIN concept_name c
                      ON c.concept_id = o.value_coded   WHERE o.concept_id = 162240 and o.voided = 0) Reg
                    ON Reg.encounter_id = e.encounter_id
                
                     LEFT JOIN (SELECT DateDerniereDispensation, MD.person_id, nombreJourTTT, RegimeDispensation, DateFinTrai, ADDDATE(DateFinTrai, INTERVAL 28 DAY) Date90JoursApresRupture
                
                    FROM (SELECT MAX(obs_datetime) DateDernierRegime, person_id FROM obs WHERE obs_datetime <= :fin AND concept_id = 165033 AND voided = 0 GROUP BY person_id) MR
                    LEFT JOIN (SELECT value_datetime DateDerniereDispensation, person_id FROM obs WHERE concept_id = 165010 AND voided = 0) MD
                  ON MR.person_id = MD.person_id AND MR.DateDernierRegime = MD.DateDerniereDispensation
                
                   LEFT JOIN (SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0) J ON
                   J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
                
                   LEFT JOIN (SELECT person_id, value_datetime DateFinTrai, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0) JD
                   ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
                
                   LEFT JOIN (SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                                  (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                                  (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                               WHERE c.concept_id = o.value_coded ) R
                              ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id) D
                   ON D.person_id = pi.patient_id
                
                  LEFT JOIN (SELECT value_datetime DateProchainRDV, ADDDATE(value_datetime, INTERVAL 29 DAY) DatePerduDeVue, encounter_id FROM obs WHERE concept_id = 5096 and voided = 0) RDV
                    ON RDV.encounter_id = e.encounter_id
                
                LEFT JOIN (SELECT value_coded Grossesse, encounter_id FROM obs WHERE concept_id = 5272 AND voided = 0) G
                    ON G.encounter_id = e.encounter_id
                
                LEFT JOIN (SELECT value_coded Allaitement, encounter_id FROM obs WHERE concept_id = 164764 AND voided = 0) A
                    ON A.encounter_id = e.encounter_id
                
                
                WHERE e.location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                      AND ((IF (ADDDATE(DateFinTrai, INTERVAL 29 DAY)>= IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>= ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY), ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY)),
                																						ADDDATE(DateFinTrai, INTERVAL 29 DAY),
                																						IF(ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY)>= ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY), ADDDATE(ADDDATE(DateDerniereVisite, INTERVAL NJTTT.nbreJourTTT DAY), INTERVAL 29 DAY),ADDDATE(RDV.DateProchainRDV, INTERVAL 29 DAY))
                			) BETWEEN :debut AND :fin) OR
                           (DateDeces BETWEEN :debut AND :fin) OR
                           (DateTransfert BETWEEN :debut AND :fin) OR
                		   (DateArret BETWEEN :debut AND :fin) OR
                		   (DateNegatif BETWEEN :debut AND :fin))
                    AND pi.patient_id NOT IN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime < :debut AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id) AND voided = 0)
                    AND pi.patient_id NOT IN (SELECT person_id FROM obs WHERE concept_id = 164595 AND value_datetime > DateAdmission AND value_datetime < :debut AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id) AND voided = 0)
                	AND pi.patient_id NOT IN (SELECT person_id FROM obs WHERE concept_id = 165068 AND value_datetime > DateAdmission AND value_datetime < :debut AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id) AND voided = 0)
                	AND pi.patient_id NOT IN (SELECT person_id FROM obs WHERE concept_id = 163511 AND value_datetime < :debut AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id) AND voided = 0)
                GROUP BY e.patient_id
                HAVING Motif IS NOT NULL
                	) _ """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 5 : Demandes d'examen au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_demandeexamen(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
              :nom_district AS District,
              :nom_site    AS Site,
              pi.identifier IdentifiantPatient,
              UPID,
              DateAdmission,
              p.birthdate DateNaissance,
              p.gender,
              FLOOR(DATEDIFF(:fin, p.birthdate)/365) AS Age,
              DateARV DateInitiationARV,
               /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
               PopGen as PopHautVulnerable,
               IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
            	Allaite,
            	Enceinte,
            	datedemande,
            	HeurePrev,
            	MotifPrev,
            	TypePrev,
            	Sdemande,
            	dstatut,
            	mstatut,
            	LaboNo,
            	enresultat,
            	cvcopie,
            	cvbrute,
            	cvlog,
            	cvresultat,
            	Released,
            	Reception,
            	DatePrel,
            	DateRecep,
            	DateValT,
              :location_id as location_id,
            	:fin AS periode,
                :mois_annee AS periodecode
            
            FROM (SELECT encounter_datetime datedemande, patient_id, location_id, encounter_id
                  FROM encounter
                  WHERE encounter_type = 20 AND voided = 0 AND encounter_datetime BETWEEN :debut AND :fin) e
              LEFT JOIN patient_identifier pi
                ON pi.patient_id = e.patient_id AND pi.identifier_type = 3
            
            /* Insertion code UPID au listing */ 
              LEFT JOIN
              (
              SELECT
                    identifier UPId, patient_id
              FROM
                    patient_identifier
              WHERE
                    identifier_type =6 and voided = 0)
                    patient_UPID ON patient_UPID.patient_id = pi.patient_id          
            
            /* Fin Insertion code UPID au listing */
            
              LEFT JOIN person p
                ON p.person_id = e.patient_id
              LEFT JOIN (SELECT
                           MAX(encounter_datetime) DateAdmission,
                           patient_id, encounter_id
                         FROM encounter
                         WHERE encounter_type = 1 AND voided = 0
                               AND encounter_datetime <= :fin
                         GROUP BY patient_id) I
                ON I.patient_id = e.patient_id
            
             LEFT JOIN (SELECT encounter_id, DATE_FORMAT(value_datetime, "%%H:%%i") HeurePrev
                           FROM obs o WHERE concept_id = 165254 AND o.voided = 0) hprev
                ON hprev.encounter_id = e.encounter_id
            	
             LEFT JOIN (SELECT encounter_id, 
            			IF(value_coded = 165257, 'CV contrôle sous ARV',
                           IF(value_coded = 160569, 'Échec virologique',
                                IF(value_coded = 160566, 'Échec immunologique',
                                   IF(value_coded = 163523, 'Échec clinique',
            							IF(value_coded = 165250, 'Autres (à préciser)',NULL))))) MotifPrev
                           FROM obs o WHERE concept_id = 165258 AND o.voided = 0) mprev
                ON mprev.encounter_id = e.encounter_id
            	
             LEFT JOIN (SELECT encounter_id, 
            			IF(value_coded = 165252, 'Plasma',
                           IF(value_coded = 165251, 'DBS',
                                IF(value_coded = 165279, 'PSC',NULL))) TypePrev
                           FROM obs o WHERE concept_id = 165253 AND o.voided = 0) tprev
                ON tprev.encounter_id = e.encounter_id
            	
            		 LEFT JOIN (SELECT encounter_id, 
            			IF(value_coded = 1065, 'Oui',
                           IF(value_coded = 1066, 'Non',NULL)) Allaite
                           FROM obs WHERE concept_id = 5632 AND voided = 0) Alla
                ON Alla.encounter_id = e.encounter_id
            	
            	
            		 LEFT JOIN (SELECT encounter_id, 
            			IF(value_coded = 1065, 'Oui',
                           IF(value_coded = 1066, 'Non',NULL)) Enceinte
                           FROM obs o WHERE concept_id = 5272 AND o.voided = 0) Enc
                ON Enc.encounter_id = e.encounter_id
            	
            LEFT JOIN (
                SELECT 
                    encounter_id, 
                    IF(fulfiller_status = "EXCEPTION" AND fulfiller_comment <> "CANCELLED", "Rejeté",
                    IF(fulfiller_status = "EXCEPTION" AND fulfiller_comment = "CANCELLED", "Annulé",
                    IF(fulfiller_status = "IN_PROGRESS" AND fulfiller_comment = "INPROGRESS", "En cours",
                    IF(fulfiller_status = "RECEIVED" AND fulfiller_comment = "ACCEPTED", "Reçu au labo",
                    IF(fulfiller_status = "RECEIVED" AND fulfiller_comment = "REQUESTED", "Envoyé",
                    IF(fulfiller_status IS NULL AND fulfiller_comment IS NULL, "Non soumis",
                    IF(fulfiller_status = "COMPLETED", "Réalisé", NULL))))))) AS Sdemande
                FROM orders
            ) sdem ON sdem.encounter_id = e.encounter_id
            	
            	
             LEFT JOIN (SELECT encounter_id, date_activated dstatut
                           FROM orders) dsta
                ON dsta.encounter_id = e.encounter_id
            	
            LEFT JOIN (SELECT encounter_id,  fulfiller_comment mstatut
                           FROM orders WHERE fulfiller_comment <> "CANCELLED" AND fulfiller_status = "EXCEPTION") msta
                ON msta.encounter_id = e.encounter_id
            	
            LEFT JOIN (SELECT encounter_id,  accession_number LaboNo
                           FROM orders) labon
                ON labon.encounter_id = e.encounter_id
            	
            
            LEFT JOIN (
                SELECT 
                    encounter_id AS enresultat,
                    value_text,
                    person_id
                FROM obs
                WHERE voided = 0 AND value_text IS NOT NULL AND value_text <> ''
            ) enrst
            ON enrst.value_text = labon.LaboNo 
               AND enrst.person_id = e.patient_id 
               AND labon.LaboNo IS NOT NULL AND labon.LaboNo <> ''
            
             LEFT JOIN (SELECT encounter_id, value_numeric cvcopie
                           FROM obs o WHERE concept_id = 856 AND o.voided = 0) cvcop
                ON cvcop.encounter_id = enrst.enresultat
            
             LEFT JOIN (SELECT encounter_id, value_numeric cvlog
                           FROM obs o WHERE concept_id = 164596 AND o.voided = 0) cvl
                ON cvl.encounter_id = enrst.enresultat
            
             LEFT JOIN (SELECT encounter_id, value_text cvbrute
                           FROM obs o WHERE concept_id = 165275 AND o.voided = 0) cvbr
                ON cvbr.encounter_id = enrst.enresultat
            
             LEFT JOIN (SELECT encounter_id, value_datetime Released
                           FROM obs o WHERE concept_id = 165276 AND o.voided = 0) relea
                ON relea.encounter_id = enrst.enresultat
            
             LEFT JOIN (SELECT encounter_id, obs_datetime Reception
                           FROM obs o WHERE concept_id = 162086 AND o.voided = 0) rec
                ON rec.encounter_id = enrst.enresultat
            	
             LEFT JOIN (SELECT encounter_id, obs_datetime DatePrel
                           FROM obs o WHERE concept_id = 165052 AND o.voided = 0) Datepre
                ON Datepre.encounter_id = enrst.enresultat
            	
             LEFT JOIN (SELECT encounter_id, obs_datetime DateRecep
                           FROM obs o WHERE concept_id = 165284 AND o.voided = 0) DateRec
                ON DateRec.encounter_id = enrst.enresultat
            	
             LEFT JOIN (SELECT encounter_id, obs_datetime DateValT
                           FROM obs o WHERE concept_id = 165283 AND o.voided = 0) DateValtec
                ON DateValtec.encounter_id = enrst.enresultat
            
             LEFT JOIN (SELECT encounter_id, 
            				IF(value_coded = 1306, 'Undetectabe',
            					IF(value_coded = 1301, 'Detectable',NULL)) cvresultat
                           FROM obs o WHERE concept_id = 1305 AND o.voided = 0) cvre
                ON cvre.encounter_id = enrst.enresultat
            
                LEFT JOIN
              (
            	SELECT value_datetime DateARV, person_id, e.encounter_id FROM obs o, encounter e
                WHERE e.encounter_id = o.encounter_id AND concept_id IN (164588, 165032, 159599) AND o.voided = 0 AND encounter_type = 1 GROUP BY person_id) InitARV
            	ON pi.patient_id= InitARV.person_id
            
            /* Debut update yakro 17-05-2023*/
            LEFT JOIN (SELECT value_text PopHautRisque, encounter_id FROM obs WHERE concept_id = 164497 and voided = 0) HR2
                 ON HR2.encounter_id= I.encounter_id
              LEFT JOIN
              (
                SELECT
            		IF(value_coded = 1066, 'POP GENERALE',
                           IF(value_coded = 160578, 'HSH',
                                IF(value_coded = 160579, 'PS',
                                   IF(value_coded = 105, 'UD',
            							IF(value_coded = 164770, 'Population Carcerale',
            								IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, encounter_id FROM obs WHERE concept_id = 160581 AND voided = 0
              ) HR1 ON HR1.encounter_id = I.encounter_id
            LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
            					IF(value_coded = 1065, 'OUI', NULL)) PopGen, encounter_id from obs where concept_id = 165013 and voided = 0) HR3
            			ON HR3.encounter_id = I.encounter_id		
            /* Fin update yakro 17-05-2023*/
            
            WHERE
             e.location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
            Order by datedemande DESC """ )
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 6 : Biologie au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_biologie(d, f, ctx, mois_annee):
    sql = text("""SELECT
              :nom_region   AS Region,
              :nom_district AS District,
              :nom_site    AS Site,
              pi.identifier IdentifiantPatient,UPID,
              DateAdmission,
              NULL AS DateEnrolementSoinVIH,
              p.birthdate DateNaissance,
              p.gender,
              FLOOR(DATEDIFF(:fin, p.birthdate)/365) AS Age,
              DateBilan,
              TypeVIH,
              Allaite,
              Enceinte,
              CD4Percent,
              CD4Number,
              CVLog,
              CVNumber,
              AntigeneHbs,
              GlobuleBlanc,
              Hemoglobine,
              Hematie,
              Hematocrite,
              Plaquette,
              LymphocyteCount,
              LymphocytePourcent,
              NeutrophylCount,
              NeutrophylPourcent,
              EosinophylCount,
              EosinophylPourcent,
              VGM,
              TGO_ASAT,
              TGP_ALAT,
              Uree,
              UreeUnit,
              Creatinine,
              CreatinineUnit,
              Glycemie,
              GlycemieUnit,
              CholesterolTotal,
              HDLCholesterol,
              Amylase,
              ProteineBandeltte,
              Triglyceride,
              RxPoumons,
              CancerColUterus,
              DateRelease,
              DatePrel,
              DateRecep,
              DateValT,
              TypePrel,
              Labno,
              cvbrute,
              cvresultat,
               /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
               PopGen as PopHautVulnerable, 
               IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
               :location_id as location_id,
               :fin AS periode,
               :mois_annee AS periodecode
            
            FROM (SELECT encounter_datetime DateBilan, patient_id, location_id, encounter_id
                  FROM encounter
                  WHERE encounter_type = 8 AND voided = 0 AND encounter_datetime BETWEEN :debut AND :fin) e
              LEFT JOIN patient_identifier pi
                ON pi.patient_id = e.patient_id AND pi.identifier_type = 3
            
            /* Insertion code UPID au listing */ 
              LEFT JOIN
              (
              SELECT
                    identifier UPId, patient_id
              FROM
                    patient_identifier
              WHERE
                    identifier_type =6 and voided = 0)
                    patient_UPID ON patient_UPID.patient_id = pi.patient_id          
            
            /* Fin Insertion code UPID au listing */
            
              LEFT JOIN person p
                ON p.person_id = e.patient_id
              LEFT JOIN (SELECT
                           MAX(encounter_datetime) DateAdmission,
                           patient_id
                         FROM encounter
                         WHERE encounter_type = 1 AND voided = 0
                               AND encounter_datetime <= :fin
                         GROUP BY patient_id) I
                ON I.patient_id = e.patient_id
              LEFT JOIN (SELECT
                           IF(value_coded = 164453, 'Non précisé',
                              IF(value_coded = 164452, 'VIH 1 + 2',
                                 IF(value_coded = 164450, 'VIH 1',
                                    IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVIH,
                           encounter_id
                         FROM obs
                         WHERE concept_id = 163623 AND voided = 0) TV ON TV.encounter_id = e.encounter_id
            			 
            	LEFT JOIN (SELECT value_datetime DateInitiationARV, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id
            				AND concept_id IN (164588, 165032, 159599) AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) IARV
                ON IARV.person_id = pi.patient_id
            	
            	/* update yakro 16-05-2023, Ajout de Type de population */
            	LEFT JOIN (SELECT value_text PopHautRisque, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 164497 and o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) HR2
                 ON HR2.person_id= pi.patient_id
              LEFT JOIN
              (
                SELECT
                           IF(value_coded = 160578, 'HSH',
                              IF(value_coded = 1066, 'POP GENERALE',
                                IF(value_coded = 160579, 'PS',
                                   IF(value_coded = 105, 'UD',
                          IF(value_coded = 164770, 'Population Carcerale',
                            IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 160581 AND o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id
              ) HR1 ON HR1.person_id = pi.patient_id
            LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
                      IF(value_coded = 1065, 'OUI', NULL)) PopGen, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 165013 and o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) HR3
                  ON HR3.person_id = pi.patient_id    
            /* Fin update yakro 17-05-2023*/
            
            		 LEFT JOIN (SELECT encounter_id, 
            			IF(value_coded = 1065, 'Oui',
                           IF(value_coded = 1066, 'Non',NULL)) Allaite
                           FROM obs WHERE concept_id = 164764 AND voided = 0) Alla
                ON Alla.encounter_id = e.encounter_id
            	
            	
            		 LEFT JOIN (SELECT encounter_id, 
            			IF(value_coded = 1065, 'Oui',
                           IF(value_coded = 1066, 'Non',NULL)) Enceinte
                           FROM obs o WHERE concept_id = 5272 AND o.voided = 0) Enc
                ON Enc.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric CD4Percent
                           FROM obs WHERE concept_id = 730 AND voided = 0) LCD4p
                ON LCD4p.encounter_id = e.encounter_id
              LEFT JOIN (SELECT encounter_id, value_numeric CD4Number
                           FROM obs WHERE concept_id = 5497 AND voided = 0) LCD4n
                ON LCD4n.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric CVLog
                           FROM obs WHERE concept_id = 164596 AND voided = 0) LCVl
                ON LCVl.encounter_id = e.encounter_id
            
             LEFT JOIN (SELECT encounter_id, value_text Labno
                           FROM obs WHERE concept_id = 162086 AND voided = 0) Labo
                ON Labo.encounter_id = e.encounter_id
            
             LEFT JOIN (SELECT encounter_id, value_text cvbrute
                           FROM obs WHERE concept_id = 165275 AND voided = 0) cvb
                ON cvb.encounter_id = e.encounter_id
            
             LEFT JOIN (SELECT encounter_id, 
            				IF(value_coded = 1306, 'Undetectabe',
            					IF(value_coded = 1301, 'Detectable',NULL)) cvresultat
                           FROM obs o WHERE concept_id = 1305 AND o.voided = 0) cvres
                ON cvres.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric CVNumber
                           FROM obs o WHERE concept_id = 856 AND o.voided = 0) LCVc
                ON LCVc.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id,
                           IF(value_coded = 1065, 'OUI',
                              IF(value_coded = 1066, 'NON', NULL )) AntigeneHbs FROM obs WHERE concept_id = 164597 AND voided = 0) Hbs
                ON Hbs.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric GlobuleBlanc
                           FROM obs o WHERE concept_id = 678 AND o.voided = 0) GB
                ON GB.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Hemoglobine
                           FROM obs o WHERE concept_id = 21 AND o.voided = 0) HB
                ON HB.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Hematocrite
                           FROM obs o WHERE concept_id = 1015 AND o.voided = 0) HT
                ON HT.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Plaquette
                           FROM obs o WHERE concept_id = 729 AND o.voided = 0) Plq
                ON Plq.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric LymphocytePourcent
                           FROM obs o WHERE concept_id = 1338 AND o.voided = 0) LymPcent
                ON LymPcent.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric LymphocyteCount
                           FROM obs o WHERE concept_id = 952 AND o.voided = 0) LymC
                ON LymC.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric NeutrophylPourcent
                           FROM obs o WHERE concept_id = 1336 AND o.voided = 0) NeutPcent
                ON NeutPcent.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric NeutrophylCount
                           FROM obs o WHERE concept_id = 1330 AND o.voided = 0) NeutC
                ON NeutC.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric EosinophylPourcent
                           FROM obs o WHERE concept_id = 1340 AND o.voided = 0) EoPcent
                ON EoPcent.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric EosinophylCount
                           FROM obs WHERE concept_id = 1332 AND voided = 0) EoC
                ON EoC.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Hematie
                           FROM obs WHERE concept_id = 679 AND voided = 0) HM
                ON HM.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric VGM
                           FROM obs WHERE concept_id = 851 AND voided = 0) VG
                ON VG.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric TGO_ASAT
                           FROM obs WHERE concept_id = 653 AND voided = 0) TGO
                ON TGO.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric TGP_ALAT
                           FROM obs WHERE concept_id = 654 AND voided = 0) TGP
                ON TGP.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Uree
                           FROM obs o WHERE concept_id = 857 AND o.voided = 0) Ur
                ON Ur.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, IF(value_coded = 164598, 'g/L', IF(value_coded = 164599, 'mmol/L', NULL ))  UreeUnit
                           FROM obs o WHERE concept_id = 164602  AND o.voided = 0) Uu
                ON Uu.encounter_id = e.encounter_id
            
               LEFT JOIN (SELECT encounter_id, value_numeric Creatinine
                           FROM obs o WHERE concept_id = 790 AND o.voided = 0) Creat
                ON Creat.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, IF(value_coded = 164600, 'mg/L', IF(value_coded = 164601, 'µmol/L', NULL ))  CreatinineUnit
                           FROM obs o WHERE concept_id = 164604 AND o.voided = 0) CreatU
                ON CreatU.encounter_id = e.encounter_id
            
               LEFT JOIN (SELECT encounter_id, value_numeric Glycemie
                           FROM obs o WHERE concept_id = 887 AND o.voided = 0) Gly
                ON Gly.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, IF(value_coded = 164598, 'g/L', IF(value_coded = 164599, 'mmol/L', NULL ))  GlycemieUnit
                           FROM obs o WHERE concept_id = 164605 AND o.voided = 0) GlyU
                ON GlyU.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric CholesterolTotal
                           FROM obs WHERE concept_id = 1006 AND voided = 0) ChoT
                ON ChoT.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Amylase
                           FROM obs WHERE concept_id = 1299 AND voided = 0) AM
                ON AM.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric HDLCholesterol
                           FROM obs WHERE concept_id = 1007 AND voided = 0) HDL
                ON HDL.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric ProteineBandeltte
                           FROM obs WHERE concept_id = 164606 AND voided = 0) Prot
                ON Prot.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT encounter_id, value_numeric Triglyceride
                           FROM obs WHERE concept_id = 1009 AND voided = 0) Tri
                ON Tri.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 1115, 'Normal',
                           IF(value_coded = 119137, 'Pathologie pulmonaire',
                              IF(value_coded = 164607, 'Cardiopathie',NULL))) RxPoumons, encounter_id
                         FROM obs WHERE concept_id = 12 AND voided = 0) Rx
                 ON Rx.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 703, 'Positif',
                           IF(value_coded = 664, 'Négatif', NULL)) TestGrossesse, encounter_id FROM
                obs WHERE concept_id = 45 AND voided = 0) TG
                 ON TG.encounter_id = e.encounter_id
            
              LEFT JOIN (SELECT IF(value_coded = 165016, 'Pas de lésions suspectes',
                           IF(value_coded = 165017, 'Présence de lésions suspectes', NULL)) CancerColUterus, encounter_id FROM
                obs WHERE concept_id = 165018 AND voided = 0) DCC
                 ON DCC.encounter_id = e.encounter_id
            	 
            LEFT JOIN (SELECT encounter_id, value_datetime DateRelease
                           FROM obs WHERE concept_id = 165276 AND voided = 0) Daterel
                ON Daterel.encounter_id = e.encounter_id
            	
            	LEFT JOIN (SELECT encounter_id, value_datetime DatePrel
                           FROM obs WHERE concept_id = 165052 AND voided = 0) Datepre
                ON Datepre.encounter_id = e.encounter_id
            	
            	LEFT JOIN (SELECT encounter_id, value_datetime DateRecep
                           FROM obs WHERE concept_id = 165284 AND voided = 0) DateRec
                ON DateRec.encounter_id = e.encounter_id
            	
            	LEFT JOIN (SELECT encounter_id, value_datetime DateValT
                           FROM obs WHERE concept_id = 165283 AND voided = 0) DateValtec
                ON DateValtec.encounter_id = e.encounter_id
            
            
            LEFT JOIN (SELECT IF(value_coded = 165252, 'Plasma',
                           IF(value_coded = 165251, 'DBS',
                              IF(value_coded = 165279, 'PSC',NULL))) TypePrel, encounter_id
                         FROM obs WHERE concept_id = 165253 AND voided = 0) Typp
                 ON Typp.encounter_id = e.encounter_id
            	 
            WHERE
              e.location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id); """ )
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 7 : Clients dépistés au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_clientsdepistes(d, f, ctx, mois_annee):
    sql = text("""SELECT
              :nom_region   AS Region,
              :nom_district AS District,
              :nom_site    AS Site,
                hiv_screening_hiv_screening.screening_date,
                hiv_screening_hiv_screening.screening_code,
                hiv_screening_hiv_screening.profession,
                hiv_screening_hiv_screening.age,
                hiv_screening_hiv_screening.gender,
                hiv_screening_hiv_screening.residence,
                IF ( population_type = 0 , 'Population Générale',
                			IF( population_type = 1, 'UD',
                				IF (population_type = 2, 'TS',
                					IF (population_type = 3, 'HSH',
                						IF(population_type = 4, 'PC',
                							IF (population_type = 5, 'Autres', NULL)))))) AS population_type,
                  IF ( hiv_screening_hiv_screening.screening_reason = 1 , 'IST',
                			IF( hiv_screening_hiv_screening.screening_reason = 2, 'CONFIRMATION APRES AUTO-TEST',
                				IF (hiv_screening_hiv_screening.screening_reason = 3, 'CONTACT-INDEX',
                					IF (hiv_screening_hiv_screening.screening_reason = 4, 'FEMME ENCEINTE',
                						IF(hiv_screening_hiv_screening.screening_reason = 5, 'FEMME ALLAITANTE',
                							IF (hiv_screening_hiv_screening.screening_reason = 6, 'DEPISTAGE EN COUPLE',
                								IF (hiv_screening_hiv_screening.screening_reason = 7, 'AES',
                									IF(hiv_screening_hiv_screening.screening_reason = 8, 'PrEP',
                										IF (hiv_screening_hiv_screening.screening_reason = 6, 'AUTRES(à PRECISER)',NULL))))))))) AS screening_reason,
                
                hiv_screening_hiv_screening.other_screening_reason,
                IF ( hiv_screening_hiv_screening.marital_status = 0 , 'Célibataire',
                			IF( hiv_screening_hiv_screening.marital_status = 1, 'Couple',
                				IF (hiv_screening_hiv_screening.marital_status = 2, 'Autre à préciser',NULL))) AS marital_status,
                hiv_screening_hiv_screening.other_marital_status,
                KIT1.batch_number  kit1batchnumber,
                KIT1.expiry_date kit1expiry,
                IF(hiv_screening_hiv_screening.test1_reaction=1, 'R', 'NR') as reacrtion_test1,
                hiv_screening_hiv_screening.test2_reaction,
                KIT2.batch_number kit2batchnumber,
                KIT2.expiry_date kit2expiry,
                IF(hiv_screening_hiv_screening.test3_reaction=1, 'R','')as reacrtion_test3,
                IF(hiv_screening_hiv_screening.final_result=0, 'NEG',
                  IF (hiv_screening_hiv_screening.final_result = 1, 'POS','IND')) as resultat_final_test,
                hiv_screening_hiv_screening.result_announcing_date,
                IF (hiv_screening_hiv_screening.retesting=1,'OUI', 'NON') retesting,
                hiv_screening_hiv_screening.`comment`,
                hiv_screening_screening_register_info.screening_site_type,
                hiv_screening_hiv_screening.register_info,
                if (hiv_screening_hiv_screening.sampling IS NOT NULL, 'OUI', NULL) EEQ,
                hiv_screening_screening_register_info.screening_post,
                hiv_screening_hiv_screening.location_id,
                :fin AS periode,
                :mois_annee AS periodecode
                
                FROM
                hiv_screening_hiv_screening
                INNER JOIN hiv_screening_screening_register_info ON hiv_screening_hiv_screening.register_info = hiv_screening_screening_register_info.screening_info_id
                LEFT JOIN hiv_screening_testing_kit KIT1 ON hiv_screening_screening_register_info.testing1_kit = KIT1.testing_kit_id
                LEFT JOIN hiv_screening_testing_kit KIT2 ON hiv_screening_screening_register_info.testing2_kit = KIT2.testing_kit_id
                WHERE result_announcing_date BETWEEN :debut AND :fin AND hiv_screening_hiv_screening.location_id = :location_id
                ORDER BY screening_date; """)
    return sql, _base_params(d, f, ctx, mois_annee)

def q_dispensation(d, f, ctx, mois_annee):
    sql = text("""SELECT
                * FROM (
                SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                IF (o.patient_identifier_id is not null,(SELECT identifier FROM patient_identifier p where p.patient_identifier_id = o.patient_identifier_id), IF(o.ord_numero_patient is null ,o.ord_num,o.ord_numero_patient)) numero,
                IF (o.patient_identifier_id is not null,(SELECT identifier FROM patient_identifier p where o.patient_identifier_id = p.patient_id and p.identifier_type = 6 and p.voided = 0), NULL) UPID,
                IF(o.ord_genre is null,(SELECT gender FROM person where person_id=(SELECT patient_id FROM patient_identifier p where p.patient_identifier_id = o.patient_identifier_id)),o.ord_genre) sexe,
                IF(o.ord_age is null, (FLOOR(DATEDIFF(:fin,(SELECT birthdate FROM person where person_id=(SELECT patient_id FROM patient_identifier p where p.patient_identifier_id = o.patient_identifier_id)))/365)),o.ord_age) age,
                r.regim_lib DernierRegimeDispen,
                o.ord_date_dispen DateDernierRegimeDispen,
                o.ord_nbre_jrs_trai ord_nbre_jrs_trai,
                o.ord_date_rdv DateRuptureTraitement,
                NULL AS LigneTraitement, 
                IF(patient_identifier_id IS NULL, 'Patient Mobile', 'Patient du site') Status,
                IF(ord_flag="AN", 'Annulé', 'Dispensé') Statut_D,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode
                FROM pharm_ordonnance o
                LEFT JOIN pharm_regime r ON o.regim_id=r.regim_id
                WHERE
                o.program_id=1 AND o.ord_date_dispen BETWEEN :debut AND :fin) Rq1
                UNION SELECT * FROM
                (SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                spo.operation_number numero,
                pi_upid.identifier UPID,
                IF(spd.gender is null,p.gender,spd.gender) sexe,
                IF(spd.age is null,FLOOR(DATEDIFF(:fin,p.birthdate)/365),spd.age) age,
                IF(dernreg.DernierRegimeDispen is null, disreg.DernierRegimeDispen, dernreg.DernierRegimeDispen) DernierRegimeDispen,
                IF(dtdisp.DateDernierRegimeDispen is null,spo.operation_date,dtdisp.DateDernierRegimeDispen) DateDernierRegimeDispen,
                IF(disp.treatment_duration is null,spd.treatment_duration,disp.treatment_duration) nbre_jrs_trai,
                IF(dtrup.DateRuptureTraitement is null,spd.treatment_end_date, dtrup.DateRuptureTraitement) DateRuptureTraitement,
                IF(line.LigneT is null,spd.regime_line, line.LigneT) LigneTraitement,
                IF(spd.goal = 'PEC',
                        IF (spd.encounter_id IS NULL, 'Patient Mobile', 'Patient du site'), '') Status,
                IF (spo.operation_status = 2, 'Annulé', IF (spo.operation_status = 3, 'Dispensé', IF (spo.operation_status = 4,'Saisie en cours', ''))) Statut_D,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode
                FROM supply_product_dispensation spd
                LEFT JOIN (SELECT * FROM encounter WHERE voided = 0) e ON spd.encounter_id = e.encounter_id
                LEFT JOIN (SELECT * FROM patient_identifier p WHERE identifier_type = 3 and voided = 0) pi_pec ON e.patient_id = pi_pec.patient_id
                LEFT JOIN (SELECT * FROM patient_identifier p WHERE identifier_type = 6 and voided = 0) pi_upid ON e.patient_id = pi_upid.patient_id
                LEFT JOIN person p ON pi_pec.patient_id = p.person_id
                LEFT JOIN (SELECT * FROM supply_product_operation WHERE voided=0) spo ON spo.product_operation_id = spd.product_operation_id
                LEFT JOIN (SELECT encounter_id, value_numeric treatment_duration FROM obs WHERE concept_id = 165011 AND voided = 0) disp ON e.encounter_id = disp.encounter_id
                LEFT JOIN (SELECT encounter_id, value_datetime DateRuptureTraitement FROM obs WHERE concept_id = 165040 AND voided = 0) dtrup ON e.encounter_id = dtrup.encounter_id
                LEFT JOIN (SELECT encounter_id, value_coded, 
                        IF (value_coded = 164730, "1",
                            IF (value_coded = 164732, "2",
                                IF (value_coded = 164734, "3", ""))) LigneT FROM obs WHERE concept_id = 164767 AND voided = 0) line ON e.encounter_id = line.encounter_id 
                LEFT JOIN (SELECT ob.encounter_id, ob.value_coded, cn.name DernierRegimeDispen FROM obs ob
                            LEFT JOIN (SELECT concept_id, name FROM concept_name WHERE voided = 0 GROUP BY name) cn ON cn.concept_id = ob.value_coded
                                WHERE ob.concept_id = 165033 AND ob.voided = 0) dernreg ON e.encounter_id = dernreg.encounter_id
                LEFT JOIN (SELECT product_regime_id, cnm.name DernierRegimeDispen FROM supply_product_regime sp
                            LEFT JOIN (SELECT * FROM concept_name WHERE voided = 0 GROUP BY name) cnm ON sp.concept_id = cnm.concept_id) disreg ON spd.regime_id = disreg.product_regime_id
                LEFT JOIN (SELECT encounter_id, value_datetime DateDernierRegimeDispen FROM obs WHERE concept_id = 165010 AND voided = 0) dtdisp ON e.encounter_id = dtdisp.encounter_id
                WHERE DateDernierRegimeDispen BETWEEN :debut AND :fin ) Rq2
                ORDER BY DateDernierRegimeDispen ASC; """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 8 : Visites de suivi au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_visitedesuivi(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                I.patient_id,
                Identifiant,
                UPID,
                Naissance,
                Age,
                Sexe,
                I.DateAdmission,
                NULL AS DateEnrolementSoinVIH,
                DateTest,
                DateVisite,
                Poids, Taille,
                RDV.DateProchainRDV,
                Rcv,
                DateARV,
                SARV.StatutARV,
                MotifArretARV,
                DateDerniereDispensation,
                DateRuptureMedicament,
                RegimePrescrit,
                RegimeDispensation,
                NJTTT.nbreJourTTT,
                CTX.SousCTX,
                nbreJourCTX, MotifArretCTX,
                EN.EtatNutritionnel,
                IF(S1.cn1 = 1, 'conseils nutritionnels',
                    IF(S2.cn2 = 1,'supl. Micronutriments',
                        IF(S3.cn3 = 1,'Aliment de complément',
                        IF(S4.cn4 =1,'PAS (Produits Alimentaires Spécialisés)',
                            IF(S5.cn5 =1,'Apport en vivre',null))))) AS Soutient ,
                IF(ResultatNutri.resultatNutri =164743, 'Toujours sous traitement',
                    IF(ResultatNutri.resultatNutri =164187,'Guéri',
                        IF(ResultatNutri.resultatNutri =164744,'Echec au Traitement',
                        IF(ResultatNutri.resultatNutri =164745,'Abandon',
                            IF(ResultatNutri.resultatNutri =163581,'Non Applicable',null))))) AS ResultatTraitementNutri,
                IF(SPDP1.spdp1=1 AND SPDP2.spdp2=1 AND SPDP3.spdp3=1 AND SPDP4.spdp4=1 AND SPDP5.spdp5=1 AND SPDP6.spdp6=1 AND SPDP7.spdp7=1 ,'Oui','Non' )
                    AS SPDP,
                IF(SPDP1.spdp1=1,'Oui','Non') as prevention ,
                IF(SPDP2.spdp2=1,'Oui','Non') as conseilPrevention ,
                IF(SPDP3.spdp3=1,'Oui','Non') as observance ,
                IF(SPDP4.spdp4=1,'Oui','Non') as rechercheIST ,
                IF(SPDP5.spdp5=1,'Oui','Non') as planiningFamilial ,
                IF(SPDP6.spdp6=1,'Oui','Non') as preservatif ,
                IF(SPDP7.spdp7=1,'Oui','Non') as planReductionRisque ,
                IF(RechercheTB = 1 , 'OUI', 'NON') RechercheActive,
                ResultatRechercheActiveTB,
                DiagnostiqueTB,
                TTTB.StatutTB,
                RTTTB.resultatTraiteTB,
                grossesseEnCours,
                dateaccouchement, fingrossesse,
                datefingrossesse, Issuegrossesse,
                allaitementEnCours,
                datedebutallait, arretallaitement,
                datearretallaitement,
                TypeVih,
                LCD4d.LastCD4Date,
                LCD4p.LastCD4Percent,
                LCD4n.LastCD4Number,
                LastCVDate,
                LastCVLog,
                LastCVNumber,
                D.nombreJourTTT,
                StadeCDC, StadeOMS,
                prisecorectARV,
                hr_combined.PopGen as PopHautVulnerable, 
                IF(hr_combined.PopHautRisque1 = 'Autres', CONCAT('Autres: ', hr_combined.PopHautRisque2), hr_combined.PopHautRisque1) TypePopulation,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode
                FROM
                (SELECT
                    patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
                FROM
                    patient_identifier i, person p
                WHERE
                    p.person_id = i.patient_id AND i.voided = 0 AND preferred = 1 AND i.identifier_type = 3
                ) pi

                LEFT JOIN
                    (SELECT
                        identifier UPID, patient_id
                    FROM
                    patient_identifier 
                    where identifier_type = 6 and voided=0
                    ) patient_UPID
                    ON patient_UPID.patient_id = pi.patient_id

                INNER JOIN (SELECT encounter_datetime DateVisite, patient_id, encounter_id FROM encounter WHERE encounter_type = 2 AND voided =0 AND
                                location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)
                                AND encounter_datetime BETWEEN :debut AND :fin) e
                    ON pi.patient_id = e.patient_id

                LEFT JOIN
                (
                    SELECT
                    DateAdmission, e.patient_id, encounter_id 
                    FROM
                    encounter e,
                    (SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin GROUP BY patient_id) FI
                    WHERE
                    e.encounter_type = 1
                    AND e.voided = 0
                    AND e.encounter_datetime <= :fin
                    AND FI.DateAdmission = e.encounter_datetime
                    AND FI.patient_id = e.patient_id
                    AND location_id = :location_id
                    GROUP BY patient_id
                ) I ON I.patient_id = pi.patient_id

                LEFT JOIN
                  (
                    SELECT encounter_id,
                    MAX(CASE WHEN concept_id = 164497 THEN value_text END) as PopHautRisque2,
                    MAX(CASE WHEN concept_id = 160581 THEN CASE WHEN value_coded = 1066 THEN 'POP GENERALE' WHEN value_coded = 160578 THEN 'HSH' WHEN value_coded = 160579 THEN 'PS' WHEN value_coded = 105 THEN 'UD' WHEN value_coded = 164770 THEN 'Population Carcerale' WHEN value_coded = 164052 THEN 'Autres' END END) as PopHautRisque1,
                    MAX(CASE WHEN concept_id = 165013 THEN CASE WHEN value_coded = 1066 THEN 'NON' WHEN value_coded = 1065 THEN 'OUI' END END) as PopGen
                    FROM obs WHERE voided = 0 AND concept_id IN (164497,160581,165013)
                    GROUP BY encounter_id
                  ) hr_combined ON hr_combined.encounter_id = I.encounter_id


                LEFT JOIN (SELECT value_datetime DateProchainRDV, encounter_id FROM obs WHERE concept_id = 5096) RDV
                    ON RDV.encounter_id = e.encounter_id

                LEFT JOIN (
                            SELECT c.name RegimePrescrit, encounter_id FROM obs o LEFT JOIN concept_name c
                                ON c.concept_id = o.value_coded   WHERE o.concept_id = 162240  AND c.locale_preferred = 1) R
                    ON R.encounter_id = e.encounter_id

                LEFT JOIN (SELECT value_numeric nbreJourTTT, encounter_id FROM obs WHERE concept_id = 164590 AND voided = 0) NJTTT
                    ON NJTTT.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn1, encounter_id FROM obs WHERE concept_id = 164593 AND voided = 0) S1
                    ON S1.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn2, encounter_id FROM obs WHERE concept_id = 164393 AND voided = 0) S2
                    ON S2.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn3, encounter_id FROM obs WHERE concept_id = 164018 AND voided = 0) S3
                    ON S3.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn4, encounter_id FROM obs WHERE concept_id = 164019 AND voided = 0) S4
                    ON S4.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) cn5, encounter_id FROM obs WHERE concept_id = 164034 AND voided = 0) S5
                    ON S5.encounter_id = e.encounter_id

                LEFT JOIN (SELECT value_coded resultatNutri, encounter_id FROM obs WHERE concept_id = 164769 AND voided = 0) ResultatNutri
                    ON ResultatNutri.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp1, encounter_id FROM obs WHERE concept_id = 164308 AND voided = 0) SPDP1
                    ON SPDP1.encounter_id = e.encounter_id
                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp2, encounter_id FROM obs WHERE concept_id = 164076 AND voided = 0) SPDP2
                    ON SPDP2.encounter_id = e.encounter_id
                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp3, encounter_id FROM obs WHERE concept_id = 164541 AND voided = 0) SPDP3
                    ON SPDP3.encounter_id = e.encounter_id
                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp4, encounter_id FROM obs WHERE concept_id = 164353 AND voided = 0) SPDP4
                    ON SPDP4.encounter_id = e.encounter_id
                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp5, encounter_id FROM obs WHERE concept_id = 1382 AND voided = 0) SPDP5
                    ON SPDP5.encounter_id = e.encounter_id
                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp6, encounter_id FROM obs WHERE concept_id = 164306 AND voided = 0) SPDP6
                    ON SPDP6.encounter_id = e.encounter_id
                LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) spdp7, encounter_id FROM obs WHERE concept_id = 164312 AND voided = 0) SPDP7
                    ON SPDP7.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 1256, 'Début',
                                    IF(value_coded = 1257, 'En cours',
                                        IF(value_coded = 1260, 'Arrêt Traitement',
                                            IF(value_coded = 1259, 'Modification',
                                                IF(value_coded = 1107, 'Aucun',
                                                IF(value_coded = 160121, 'Reprise', NULL)))))) StatutARV, encounter_id FROM obs WHERE concept_id = 1255) SARV
                    ON SARV.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 164506, 'Aucun',
                                    IF(value_coded  = 164508, 'Début',
                                        IF( value_coded = 164507, 'En cours',
                                            IF(value_coded = 164509, 'Arrêt de Traitement', NULL)))) SousCTX, encounter_id FROM obs WHERE concept_id IN (164773,164505)) CTX
                    ON CTX.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 164168, 'Pas d évaluation',
                                    IF(value_coded = 164166, 'Normal',
                                        IF(value_coded = 164163, 'Malnutrition modérée',
                                            IF(value_coded = 164165, 'Malnutrition Sévère sans complication',
                                                IF(value_coded = 164164, 'Malnutrition Sévère avec Complication',
                                                IF(value_coded = 164167, 'Obésité', NULL)))))) EtatNutritionnel, encounter_id FROM obs WHERE concept_id = 164162) EN
                    ON EN.encounter_id = e.encounter_id

                LEFT JOIN (SELECT encounter_id, IF(value_numeric IS NULL, value_coded, value_numeric) RechercheTB FROM obs WHERE concept_id IN (1660, 1487, 133027, 140936, 1494, 124068, 164725) AND voided = 0 GROUP BY encounter_id) RTB
                    ON RTB.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 1660, 'Non suspect TB',
                                    IF(value_coded = 164754, 'Exposé et non suspect',
                                        IF(value_coded = 162886, 'Suspect TB et Référence', NULL))) ResultatRechercheActiveTB, encounter_id FROM obs WHERE concept_id = 160108 AND voided = 0) RRA
                    ON RRA.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 164761, 'Pas de TB',
                                    IF(value_coded = 164762, 'TB Diagnostiquée', NULL)) DiagnostiqueTB, encounter_id
                            FROM obs WHERE concept_id = 164772 AND voided = 0) DTB
                    ON DTB.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 164363, 'Sans TTT',
                                    IF(value_coded = 164147, 'Début TTT',
                                        IF(value_coded = 164431, 'En cours TTT',
                                            IF(value_coded = 164729, 'Chimio Prophylaxie INH', NULL)))) StatutTB, encounter_id FROM obs WHERE concept_id = 164430 AND voided = 0) TTTB
                    ON TTTB.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 164187, 'Guéri',
                                    IF(value_coded = 164249, 'Non guéri',
                                        IF(value_coded = 164048, 'Arrêt du traitement anti tuberculeux',
                                            IF(value_coded = 164052, 'Autres', NULL)))) resultatTraiteTB, encounter_id FROM obs WHERE concept_id = 164430 AND voided = 0) RTTTB
                    ON RTTTB.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                    IF(value_coded = 1066, 'Non',NULL)) grossesseEnCours, encounter_id FROM obs WHERE concept_id = 5272 AND voided = 0) Gross
                    ON Gross.encounter_id = e.encounter_id

                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                    IF(value_coded = 1066, 'Non',NULL)) allaitementEnCours, encounter_id FROM obs WHERE concept_id = 164764 AND voided = 0) Allaitement ON Allaitement.encounter_id = e.encounter_id

                LEFT JOIN (SELECT value_datetime DateTest, person_id FROM obs o WHERE o.concept_id = 160554 AND location_id = :location_id AND voided = 0 GROUP BY person_id) DTest
                    ON DTest.person_id = pi.patient_id

                LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastCD4Date
                            FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                        concept_id = 730 AND encounter_type = 8 AND
                                        encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) LCD4d
                    ON LCD4d.person_id = e.patient_id
                LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCD4Percent, encounter_datetime
                            FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 730 AND encounter_type = 8 AND e.voided = 0) LCD4p
                    ON LCD4p.person_id = LCD4d.person_id AND LCD4p.encounter_datetime = LCD4d.LastCD4Date

                LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCD4Number
                            FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 5497 AND encounter_type = 8) LCD4n
                    ON LCD4n.encounter_id = LCD4p.encounter_id

                LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastCVDate
                            FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                        concept_id = 164596 AND encounter_type = 8 AND encounter_datetime <= :fin  AND e.location_id = :location_id GROUP BY person_id) LCVd
                    ON LCVd.person_id = e.patient_id
                LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCVLog, encounter_datetime
                            FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 164596 AND encounter_type = 8) LCVl
                    ON LCVl.person_id = LCVd.person_id AND LCVl.encounter_datetime = LCVd.LastCVDate
                LEFT JOIN (SELECT o.person_id, e.encounter_id, value_numeric LastCVNumber
                            FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND concept_id = 856 AND encounter_type = 8) LCVc
                    ON LCVc.encounter_id = LCVl.encounter_id
                LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastVIHDate
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 163623 AND encounter_type = 8 AND encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) VIHd
                ON VIHd.person_id = e.patient_id

                LEFT JOIN (SELECT value_datetime Rcv, encounter_id FROM obs WHERE concept_id = 165282 AND voided = 0) RDVCV
                ON RDVCV.encounter_id = e.encounter_id

                LEFT JOIN
                (
                  SELECT o.person_id, encounter_datetime, patient_id,
                  IF(value_coded = 164453, 'Non précisé',
                    IF(value_coded = 164452, 'VIH 1 + 2',
                      IF(value_coded = 164450, 'VIH 1',
                          IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVih
                FROM
                encounter e, obs o
                WHERE e.encounter_id = o.encounter_id and encounter_type = 8 AND encounter_datetime <= :fin and o.concept_id = 163623 and o.voided=0
                )BioTypeVih ON BioTypeVih.person_id = VIHd.person_id and BioTypeVih.encounter_datetime = VIHd.LastVIHDate
                    
                    /* Debut Ajout POIDS DERICK*/
                  LEFT JOIN
                  (
                    SELECT encounter_id, value_numeric Poids
                    FROM obs
                    WHERE concept_id = 5089 AND voided = 0
                  ) PoidsDerniereVisite
                    ON PoidsDerniereVisite.encounter_id = e.encounter_id
                /* Fin Ajout POIDS DERICK */

                LEFT JOIN
                  (
                    SELECT encounter_id, value_numeric Taille
                    FROM obs
                    WHERE concept_id = 5090 AND voided = 0
                  ) TailleDerniereVisite
                    ON TailleDerniereVisite.encounter_id = e.encounter_id

                  LEFT JOIN
                (
                  SELECT IF(value_coded = 1204, '1',
                            IF(value_coded = 1205, '2',
                              IF(value_coded = 1206, '3',
                                  IF(value_coded = 1207, '4',NULL)))) StadeOMS, encounter_id FROM obs WHERE concept_id = 164487 AND voided = 0
                ) SOMS ON SOMS.encounter_id = e.encounter_id
               
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1201, 'A',
                            IF(value_coded = 1202, 'B',
                              IF(value_coded = 1203, 'C',
                                  IF(value_coded = 164567, 'N',NULL)))) StadeCDC, encounter_id FROM obs WHERE concept_id = 1209 AND voided = 0
                ) SCDC ON SCDC.encounter_id = e.encounter_id

              LEFT JOIN (SELECT value_numeric nbreJourCTX, encounter_id FROM obs WHERE concept_id = 164578 AND voided = 0) NJCTX
                ON NJCTX.encounter_id = e.encounter_id

              LEFT JOIN
                (
                  SELECT IF(value_coded = 121629, 'Anémie',
                            IF(value_coded = 6012, 'Allergie',
                              IF(value_coded = 133069, 'Neutropaenia',
                                  IF(value_coded = 164511, 'Autre',NULL)))) MotifArretCTX, encounter_id FROM obs WHERE concept_id = 164510 AND voided = 0
                ) CTXMOTIF ON CTXMOTIF.encounter_id = e.encounter_id

              LEFT JOIN (SELECT value_datetime dateaccouchement, encounter_id FROM obs WHERE concept_id = 5596 AND voided = 0) DA
                ON DA.encounter_id = e.encounter_id
              LEFT JOIN (SELECT IF(value_numeric IS NULL, value_coded, value_numeric ) fingrossesse, encounter_id FROM obs WHERE concept_id = 164518 AND voided = 0) FG
                ON FG.encounter_id = e.encounter_id
              LEFT JOIN (SELECT value_datetime datefingrossesse, encounter_id FROM obs WHERE concept_id = 1596 AND voided = 0) DFG
                ON DFG.encounter_id = e.encounter_id
               LEFT JOIN
                (
                  SELECT IF(value_coded = 159896, 'IVG',
                            IF(value_coded = 126127, 'Fausse couche',
                              IF(value_coded = 151849, 'Accouchement',NULL))) Issuegrossesse, encounter_id FROM obs WHERE concept_id = 161033 AND voided = 0
                ) IG ON IG.encounter_id = e.encounter_id

              LEFT JOIN (SELECT value_datetime datedebutallait, encounter_id FROM obs WHERE concept_id = 164766 AND voided = 0) DDALL
                ON DDALL.encounter_id = e.encounter_id

              LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                   IF(value_coded = 1066, 'Non',NULL)) arretallaitement, encounter_id FROM obs WHERE concept_id = 165050 AND voided = 0) AAll ON AAll.encounter_id = e.encounter_id
              
              LEFT JOIN (SELECT value_datetime datearretallaitement, encounter_id FROM obs WHERE concept_id = 164765 AND voided = 0) DAALL
                ON DAALL.encounter_id = e.encounter_id

              LEFT JOIN
                (
                  SELECT IF(value_coded = 102, 'toxicité',
                            IF(value_coded = 1754, 'Rupture de stock de médicaments',
                              IF(value_coded = 159598, 'Echec thérapeutique',
                                  IF(value_coded = 5622, 'Autre',NULL)))) MotifArretARV, encounter_id FROM obs WHERE concept_id = 1252 AND voided = 0
                ) ARVMOTIF ON ARVMOTIF.encounter_id = e.encounter_id

              LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                   IF(value_coded = 1066, 'Non',NULL)) prisecorectARV, encounter_id FROM obs WHERE concept_id = 164251 AND voided = 0) PCARV ON PCARV.encounter_id = e.encounter_id

                LEFT JOIN
                    (
                    SELECT
                        DateDerniereDispensation,
                        MD.person_id,
                        nombreJourTTT,
                        RegimeDispensation,
                        ADDDATE(DateDerniereDispensation, INTERVAL nombreJourTTT DAY) DateRuptureMedicament
                    FROM
                        (
                        SELECT
                            MAX(value_datetime) DateDerniereDispensation, person_id
                        FROM obs
                        WHERE value_datetime <= :fin AND concept_id = 165010 AND voided = 0 GROUP BY person_id
                        ) MD
                        LEFT JOIN (
                                    SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0
                                ) J
                        ON J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
                        LEFT JOIN (
                                    SELECT person_id, c.name RegimeDispensation, obs_datetime FROM obs o, concept_name c
                                    WHERE c.concept_id = o.value_coded AND o.concept_id = 165033 AND c.locale_preferred = 1
                                ) R
                            ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id
                    ) D ON D.person_id = pi.patient_id

                LEFT JOIN
                (
                    SELECT value_datetime DateARV, person_id,o.encounter_id
                    FROM obs o, encounter e
                    WHERE
                    o.encounter_id = e.encounter_id AND value_datetime <= :fin
                    AND concept_id IN (164588, 165032, 159599)
                    AND encounter_type = 1 AND o.voided = 0
                    AND e.location_id = :location_id
                    AND o.encounter_id=e.encounter_id
                    AND o.voided = 0 
                    AND e.voided = 0 
                    GROUP BY encounter_id
                ) IARV /*ON IARV.encounter_id = e.encounter_id*/
                        ON IARV.person_id=e.patient_id

                LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
                LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id) Transf
                    ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
                WHERE
                Transf.person_id IS NULL AND Deces.person_id IS NULL
                GROUP BY pi.patient_id , DateVisite
                ORDER BY pi.Identifiant, DateVisite  """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 9 : Caractéristiques patients en suivi au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_carateristiquepatient(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                Identifiant,
                UPID,
                Sexe,
                Naissance,
                Age,
                DateAdmission,
                NULL AS DateEnrolementSoinVIH,
                Ville,
                Nationalite,
                REL.Religion,
                IF (Activite IS NOT NULL,Activite,P.Profession) Profession,
                SituationMatrimoniale,
                NiveauEtude,
                ConjointInforme,
                ConjointInfecte,
                PointEntree,
                DateTest,
                DateAnnonce,
                DateDebutARV,
                V.DateDerniereVisite,
                TypeVIH,
                RegimeLine1,
                ReferencePatient,
                DateRefence,
                ReferenceOrigine,
                AntecedantARV,
                RegimeAntecedent,
                BeneficierPTME,
                CD4Pourcentage,
                CD4Nombre,
                DateRegimeLine2,
                RegimeLine2,
                DateRegimeLine3,
                RegimeLine3,
                IF(DateTransfert IS NOT NULL, 'Transféré(e)', IF(DateDeces IS NOT NULL, 'Décédé(e)', IF(DateArretTTT IS NOT NULL, 'Arret Traitement', NULL))) StatutPatient,
                IF(DateTransfert IS NOT NULL, DateTransfert, IF(DateDeces IS NOT NULL, DateDeces, IF(DateArretTTT IS NOT NULL, DateArretTTT, NULL))) DateStatutPatient,
                CodeDepistage,
                /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
                PopGen as PopHautVulnerable, 
                StadeCDC,
                StadeOMS,
                PereStatutVital,
                PereInfecte,
                MereStatutVital,
                MereInfecte,
                TuteurStatutVital,
                TuteurlegalInfecte,
                DateAnnoncesemipartielle,
                DateAnnoncepartielle,
                DateAnnonceComplete,
                IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode              
              
              FROM
                (SELECT
                  patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
                FROM
                  patient_identifier i, person p
                WHERE
                  p.person_id = i.patient_id AND
                  i.voided = 0 AND preferred = 1
                ) pi
                
              /* Insertion code UPID au listing */
                LEFT JOIN
                (
                              SELECT
                                            identifier UPId, patient_id
                              FROM
                                              patient_identifier 
                              WHERE 
              identifier_type =6 and voided=0 )
              
              patient_UPID ON patient_UPID.patient_id = pi.patient_id
                              
              /* Fin Insertion code UPID au listing */
              
                
                INNER JOIN
                (
                  SELECT
                    DateAdmission, e.patient_id, encounter_id
                  FROM
                    encounter e,
                    (SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin GROUP BY patient_id) FI
                  WHERE
                    e.encounter_type = 1
                    AND e.voided = 0
                    AND e.encounter_datetime BETWEEN :debut AND :fin
                    AND FI.DateAdmission = e.encounter_datetime
                    AND FI.patient_id = e.patient_id
                    AND location_id = :location_id
                  GROUP BY patient_id
                ) e ON e.patient_id = pi.patient_id
              
                LEFT JOIN
                (
                  SELECT IF(value_text IS NOT NULL, value_text,
                            IF(value_coded = 164492, 'IVOIRIENNE',
                              IF(value_coded = 164493, 'AUTRE',  NULL))) Nationalite, encounter_id FROM obs WHERE concept_id IN (164445,165012) AND voided = 0
                ) NAT ON NAT.encounter_id = e.encounter_id
              
              /* Ajout du code de dépistage*/
                LEFT JOIN
                (
                  SELECT value_text CodeDepistage, encounter_id FROM obs WHERE concept_id =164072 AND voided = 0
                ) CODEDEP ON CODEDEP.encounter_id = e.encounter_id
              /*Fin ajout code de dépistage*/
              
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 162893, 'Chrétien',
                            IF(value_coded = 162892, 'Musulman',
                              IF(value_coded = 162889, 'Animiste',
                                  IF(value_coded = 162891, 'Autre religion',
                                    IF(value_coded = 162890, 'Sans Religion',NULL))))) Religion, encounter_id FROM obs WHERE concept_id = 162894 AND voided = 0
                ) REL ON REL.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT value_text Activite, encounter_id FROM obs WHERE concept_id = 162904 AND voided = 0
                ) Act ON Act.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1540, 'En activité',
                            IF(value_coded = 159461, 'Retraité',
                              IF(value_coded = 123801, 'Au chomage',
                                  IF(value_coded = 5622, 'Autre',NULL)))) Profession, encounter_id FROM obs WHERE concept_id = 164496 AND voided = 0
                ) P ON P.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 5555, 'Marié(e)',
                            IF(value_coded = 1060, 'Concubinage',
                              IF(value_coded = 1057, 'Célibataire',
                                  IF(value_coded = 1059, 'Veuf(ve)',
                                    IF(value_coded = 1058, 'Divorcé(e)',NULL))))) SituationMatrimoniale, encounter_id FROM obs WHERE concept_id = 1054 AND voided = 0
                ) SM ON SM.encounter_id = e.encounter_id
              /* update yakro 17-05-2023*/
              
              LEFT JOIN (SELECT value_text PopHautRisque, encounter_id FROM obs WHERE concept_id = 164497 and voided = 0) HR2
                  ON HR2.encounter_id= e.encounter_id
                LEFT JOIN
                (
                  SELECT
                            IF(value_coded = 160578, 'HSH',
                                IF(value_coded = 1066, 'POP GENERALE',
                                  IF(value_coded = 160579, 'PS',
                                    IF(value_coded = 105, 'UD',
                            IF(value_coded = 164770, 'Population Carcerale',
                              IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, encounter_id FROM obs WHERE concept_id = 160581 AND voided = 0
                ) HR1 ON HR1.encounter_id = e.encounter_id
              LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
                        IF(value_coded = 1065, 'OUI', NULL)) PopGen, encounter_id from obs where concept_id = 165013 and voided = 0) HR3
                    ON HR3.encounter_id = e.encounter_id		
              /* Fin update yakro 17-05-2023*/
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 163582, 'Non Scolarisé(e)',
                            IF(value_coded = 1713, 'Primaire',
                              IF(value_coded = 164498, 'Seondaire',
                                  IF(value_coded = 159785, 'Supérieur',NULL)))) NiveauEtude, encounter_id FROM obs WHERE concept_id = 1712 AND voided = 0
                ) NE ON NE.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1066, 'Non',
                            IF(value_coded = 1065, 'Oui', NULL)) ConjointInforme, encounter_id FROM obs WHERE concept_id = 159423 AND voided = 0
                ) CIF ON CIF.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1066, 'Non',
                            IF(value_coded = 1065, 'Oui', NULL)) ConjointInfecte, encounter_id FROM obs WHERE concept_id = 1436
                ) CI ON CI.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_text Ville, encounter_id FROM obs WHERE concept_id = 164448 AND voided = 0) VIL
                  ON VIL.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_datetime DateTest, encounter_id FROM obs o WHERE o.concept_id = 160554 AND voided = 0) DTest
                  ON DTest.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_datetime DateAnnonce, encounter_id FROM obs o WHERE o.concept_id = 160082 AND voided = 0) DAnn
                  ON DAnn.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT IF(value_coded = 1065, 'OUI', 'NON') AntecedantARV, encounter_id FROM obs o WHERE o.concept_id = 164540 AND voided = 0) AntARV
                  ON AntARV.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT obs_id, name RegimeAntecedent, encounter_id FROM obs o, concept_name c
                  WHERE c.concept_id = o.value_coded AND o.concept_id = 165028 AND c.concept_name_type = 'FULLY_SPECIFIED' AND o.voided = 0 AND encounter_id = 44967
                ) RAnt ON RAnt.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_text IS NOT NULL, value_text,
                            IF(value_coded = 164520, 'CDV',
                              IF(value_coded = 164522, 'PTME',
                                  IF(value_coded = 164525, 'CAT/CDT',
                                    IF(value_coded = 164526, 'Medecine',
                                        IF(value_coded = 164527, 'Pédiatrie',
                                          IF(value_coded = 164528, 'IST',
                                              IF(value_coded = 164529, 'Hospitalisation',
                                                IF(value_coded = 164530, 'Auto-Référence',
                                                    IF(value_coded = 164531, 'OBC',
                                                      IF(value_coded = 164532, 'Toxicologie',
                                                          IF(value_coded = 164533, 'AES',
                                                              IF(value_coded = 165065, 'Index testing',
                                        IF(value_coded = 165066, 'Auto-Test',
                                          IF(value_coded = 165211, 'Autre établissement',
                                            IF(value_coded = 165214, 'Urgence',
                                              IF(value_coded = 165215, 'Nutrition',
                                                IF(value_coded = 165212, 'Reprise après arret volontaire',
                                          IF(value_coded = 164052, 'Autre',NULL))))))))))))))))))) PointEntree, encounter_id
                                            
                  FROM obs o WHERE o.concept_id IN (164523,164771) AND voided = 0
                ) PE ON PE.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 164537, 'Référé avec résumé',
                            IF(value_coded = 164538,'Référé sans résumé', NULL)) ReferencePatient, encounter_id FROM obs o WHERE o.concept_id = 1648 AND voided = 0
                ) Refer ON Refer.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_datetime DateRefence, encounter_id FROM obs o WHERE o.concept_id = 160649 AND voided = 0) DateRef
                  ON DateRef.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_text ReferenceOrigine, encounter_id FROM obs o WHERE o.concept_id = 164562 AND voided = 0) OrigRef
                  ON OrigRef.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1065, 'OUI',
                            IF(value_coded = 1066,'NON',
                              IF(value_coded = 1067,'Ne sait pas',
                                  IF(value_coded = 163581,'Non Applicable', NULL)))) BeneficierPTME, encounter_id FROM obs o WHERE o.concept_id = 163450 AND voided = 0
                ) BenPTME ON BenPTME.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_datetime DateDebutARV, encounter_id FROM obs o WHERE o.concept_id IN(164588, 165032, 159599) AND voided = 0 ) DARV
                  ON DARV.encounter_id = e.encounter_id
                  
              LEFT JOIN (SELECT
                            IF(value_coded = 164453, 'Non précisé',
                                IF(value_coded = 164452, 'VIH 1 + 2',
                                  IF(value_coded = 164450, 'VIH 1',
                                      IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVIH,
                            encounter_id
                          FROM obs
                          WHERE concept_id = 163623) TV ON TV.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT
                    encounter_id, E.patient_id, DateDerniereVisite
                  FROM
                    encounter E,
                    (SELECT
                      patient_id, MAX(encounter_datetime) DateDerniereVisite FROM
                      encounter WHERE encounter_datetime <= :fin AND encounter_type = 2 AND location_id = :location_id AND voided = 0 GROUP BY patient_id) LE
                  WHERE E.patient_id = LE.patient_id AND E.encounter_datetime = LE.DateDerniereVisite AND E.encounter_type = 2 AND E.voided = 0
                ) V ON pi.patient_id = V.patient_id
                
                LEFT JOIN
                (
                  SELECT DISTINCT name RegimeLine1, encounter_id FROM obs o, concept_name c
                  WHERE c.concept_id = o.value_coded AND o.concept_id = 162240 AND c.concept_name_type = 'FULLY_SPECIFIED' AND o.voided = 0
                ) RL1 ON RL1.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_numeric CD4Pourcentage, encounter_id FROM obs o WHERE o.concept_id = 730 AND voided = 0) CD4p
                  ON CD4p.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_numeric CD4Nombre, encounter_id FROM obs o WHERE o.concept_id = 5497 AND voided = 0) CD4n
                  ON CD4n.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_datetime DateRegimeLine2, encounter_id FROM obs o WHERE o.concept_id = 164581 AND voided = 0) DRL2
                  ON DRL2.encounter_id = e.encounter_id
              
                LEFT JOIN
                (
                  SELECT DISTINCT name RegimeLine2, encounter_id FROM obs o, concept_name c
                  WHERE c.concept_id = o.value_coded AND o.concept_id = 165022 AND c.concept_name_type = 'FULLY_SPECIFIED' AND o.voided = 0
                ) RL2 ON RL2.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT value_datetime DateRegimeLine3, encounter_id FROM obs o WHERE o.concept_id = 164584 AND voided = 0) DRL3
                  ON DRL3.encounter_id = e.encounter_id
                
                LEFT JOIN
                (
                  SELECT DISTINCT name RegimeLine3, encounter_id FROM obs o, concept_name c
                  WHERE c.concept_id = o.value_coded AND o.concept_id = 165025 AND c.concept_name_type = 'FULLY_SPECIFIED' AND o.voided = 0
                ) RL3 ON RL3.encounter_id = e.encounter_id
              
                LEFT JOIN (SELECT person_id, value_datetime DateDeces FROM obs WHERE concept_id = 1543 AND voided = 0) DD
                  ON DD.person_id = e.patient_id
                  
                LEFT JOIN (SELECT person_id, value_datetime DateTransfert FROM obs WHERE concept_id = 164595 AND voided = 0) DT
                  ON DT.person_id = e.patient_id
                /* Ajout Arret TTT */
                LEFT JOIN (SELECT person_id, value_datetime DateArretTTT FROM obs WHERE concept_id = 165068 AND voided = 0) DArretTTT
                  ON DArretTTT.person_id = e.patient_id
                /* Fin ajout Arret TTT */
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1204, '1',
                            IF(value_coded = 1205, '2',
                              IF(value_coded = 1206, '3',
                                  IF(value_coded = 1207, '4',NULL)))) StadeOMS, encounter_id FROM obs WHERE concept_id = 164487 AND voided = 0
                ) SOMS ON SOMS.encounter_id = e.encounter_id
               
                LEFT JOIN
                (
                  SELECT IF(value_coded = 1201, 'A',
                            IF(value_coded = 1202, 'B',
                              IF(value_coded = 1203, 'C',
                                  IF(value_coded = 164567, 'N',NULL)))) StadeCDC, encounter_id FROM obs WHERE concept_id = 1209 AND voided = 0
                ) SCDC ON SCDC.encounter_id = e.encounter_id
                
                LEFT JOIN
                (
                  SELECT IF(value_coded = 164456, 'Vivant',
                            IF(value_coded = 160432, 'Décedé',
                              IF(value_coded = 1067, 'Ne sait pas',NULL))) PereStatutVital, encounter_id FROM obs WHERE concept_id = 163647 AND voided = 0
                ) SVP ON SVP.encounter_id = e.encounter_id

                LEFT JOIN
                (
                  SELECT IF(value_coded = 1066, 'Non',
                            IF(value_coded = 1065, 'Oui', 
                                IF(value_coded = 1067, 'Ne sait pas',NULL))) PereInfecte, encounter_id FROM obs WHERE concept_id = 1397 AND voided = 0
                ) PINF ON PINF.encounter_id = e.encounter_id

                LEFT JOIN
                (
                  SELECT IF(value_coded = 164456, 'Vivant',
                            IF(value_coded = 160432, 'Décedé',
                              IF(value_coded = 1067, 'Ne sait pas',NULL))) MereStatutVital, encounter_id FROM obs WHERE concept_id = 163646 AND voided = 0
                ) MVP ON MVP.encounter_id = e.encounter_id

                LEFT JOIN
                (
                  SELECT IF(value_coded = 1066, 'Non',
                            IF(value_coded = 1065, 'Oui', 
                                IF(value_coded = 1067, 'Ne sait pas',NULL))) MereInfecte, encounter_id FROM obs WHERE concept_id = 1396 AND voided = 0
                ) MINF ON MINF.encounter_id = e.encounter_id

                LEFT JOIN
                (
                  SELECT IF(value_coded = 164456, 'Vivant',
                            IF(value_coded = 160432, 'Décedé',NULL)) TuteurStatutVital, encounter_id FROM obs WHERE concept_id = 164467 AND voided = 0
                ) TVP ON TVP.encounter_id = e.encounter_id

                LEFT JOIN
                (
                  SELECT IF(value_coded = 1066, 'Non',
                            IF(value_coded = 1065, 'Oui', 
                                IF(value_coded = 1067, 'Ne sait pas',NULL))) TuteurlegalInfecte, encounter_id FROM obs WHERE concept_id = 164471 AND voided = 0
                ) TINF ON TINF.encounter_id = e.encounter_id

                LEFT JOIN (SELECT value_datetime DateAnnoncesemipartielle, encounter_id FROM obs o WHERE o.concept_id = 165044 AND voided = 0) DASP
                  ON DASP.encounter_id = e.encounter_id
                
                LEFT JOIN (SELECT value_datetime DateAnnoncepartielle, encounter_id FROM obs o WHERE o.concept_id = 165062 AND voided = 0) DAP
                  ON DAP.encounter_id = e.encounter_id

                LEFT JOIN (SELECT value_datetime DateAnnonceComplete, encounter_id FROM obs o WHERE o.concept_id = 165064 AND voided = 0) DAC
                  ON DAC.encounter_id = e.encounter_id
              
              GROUP BY pi.patient_id """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 10 : Patients attendus au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_patientattendu(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                NumeroPatient,
                gender,
                birthdate,
                age,
                DATE(DateAdmission) DateAdmission,
                NULL AS DateEnrolementSoin,
                DATE(DateDerniereVisiteAvantPeriode) DateDerniereVisite,
                DATE(DateRDV)        DateRDV,
                DATE(DateVisite)     DateVisiteEffective,
                SousARV,
                DateDebutARV,
                DerniereChargeVirale,
                DateDerniereCV,
                CD4Nombre,
                regimeprescrit,
                NJTTT.nbreJourTTT as nbrePrescit,
                Grossesse.enCours as GrossesseEnCours,
                Allaitement.enCours as AllaitementEnCours,
                TypeVIH,
                Rcv,
                UPID,  
                PopGen as PopHautVulnerable, 
                IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
                nombreJourTTT,
                D.DateFinTrai AS DateFinTraitement,
                DateDerniereDispensation,
                RegimeDispensation,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode 
              
              FROM (SELECT identifier NumeroPatient, patient_id FROM patient_identifier where preferred=1) pi  
                
              /* Insertion code UPID au listing */ 
                LEFT JOIN
                (
                SELECT
                      identifier UPId, patient_id
                FROM
                      patient_identifier
                WHERE
                      identifier_type =6 and voided = 0)
                      patient_UPID ON patient_UPID.patient_id = pi.patient_id          
              
              /* Fin Insertion code UPID au listing */
              
              LEFT JOIN (SELECT MAX(value_datetime) DateRDV, person_id FROM obs o
                            WHERE concept_id = 5096 and o.voided = 0 AND value_datetime <= :fin GROUP BY person_id) RDV
                  ON pi.patient_id = RDV.person_id
                
                
                LEFT JOIN (SELECT Max(encounter_datetime) DateVisite, patient_id, encounter_id FROM encounter WHERE encounter_type = 2 and voided = 0 AND
                                location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)
                                AND encounter_datetime BETWEEN :debut AND :fin GROUP BY patient_id) e
                  ON pi.patient_id = e.patient_id 
                
              /* 
                
                  LEFT JOIN (SELECT MAX(value_datetime) DateRDV, person_id, patient_id FROM obs o, encounter e
                            WHERE o.encounter_id = e.encounter_id and o.concept_id = 5096 AND o.value_datetime <= :fin and e.encounter_datetime > :fin and e.encounter_type = 2 and e.voided = 0 GROUP BY person_id ) RDV
                  ON pi.patient_id = RDV.person_id
              
                */
                LEFT JOIN (SELECT encounter_datetime DateVisiteAvantPeriode, patient_id, e.encounter_id, o.value_datetime DateRDVDerniereVisite
                          FROM encounter e, obs o WHERE o.encounter_id = e.encounter_id AND encounter_type = 2
                            AND o.concept_id = 5096 and o.voided = 0 AND o.value_datetime <= :fin
                              AND e.location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)) VAP
                  ON VAP.patient_id = pi.patient_id
                
                INNER JOIN (SELECT MAX(encounter_datetime) DateDerniereVisiteAvantPeriode, patient_id FROM encounter
                          WHERE encounter_type = 2 and voided = 0 AND
                                location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)
                                AND encounter_datetime < :debut GROUP BY patient_id) DDV
                        
                  ON VAP.patient_id = DDV.patient_id AND VAP.DateVisiteAvantPeriode = DDV.DateDerniereVisiteAvantPeriode
                
                /**/
                LEFT JOIN (SELECT value_numeric CD4Nombre, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id
                      AND concept_id=5497 AND encounter_type = 1 AND o.voided = 0) cd
                  ON cd.person_id = pi.patient_id
                
                
                LEFT JOIN (SELECT c.name regimeprescrit, encounter_id FROM obs o LEFT JOIN concept_name c
                          ON c.concept_id = o.value_coded   WHERE o.concept_id = 162240 and o.voided = 0) Reg
                          ON Reg.encounter_id = VAP.encounter_id
                
                      
                LEFT JOIN (SELECT value_numeric nbreJourTTT, encounter_id FROM obs WHERE concept_id = 164590 and voided = 0) NJTTT
                  ON NJTTT.encounter_id = VAP.encounter_id
              
                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                    IF(value_coded = 1066, 'Non',NULL)) enCours, encounter_id FROM obs WHERE concept_id = 5272 and voided = 0) Grossesse
                  ON Grossesse.encounter_id = VAP.encounter_id
                
                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                    IF(value_coded = 1066, 'Non',NULL)) enCours, encounter_id FROM obs WHERE concept_id = 164764 and voided = 0) Allaitement
                          ON Allaitement.encounter_id = VAP.encounter_id
              LEFT JOIN(SELECT
                      IF(value_coded = 164453, 'Non précisé',
                      IF(value_coded = 164452, 'VIH 1+2',
                        IF(value_coded = 164450, 'VIH 1',
                          IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVIH, o.person_id
                    FROM obs o, (SELECT MAX(obs_datetime) MaxTypeVIHDate, person_id FROM obs WHERE voided = 0 AND concept_id = 163623 GROUP BY person_id) LT
                      WHERE o.concept_id = 163623 AND o.voided = 0 AND o.person_id = LT.person_id AND MaxTypeVIHDate = o.obs_datetime
                        ) TV ON TV.person_id = pi.patient_id
              
              /*
              
                */
              
                LEFT JOIN (SELECT person_id, MAX(encounter_datetime) DateDerniereCV
                          FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8
                                AND encounter_datetime <= :fin AND concept_id = 856 and o.voided = 0 GROUP BY person_id) DCV
                  ON pi.patient_id = DCV.person_id
              
                LEFT JOIN (SELECT person_id, encounter_datetime, value_numeric DerniereChargeVirale
                          FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8 AND concept_id = 856 and o.voided = 0) LCV
                  ON DCV.person_id = LCV.person_id AND LCV.encounter_datetime = DCV.DateDerniereCV
              
              LEFT JOIN (SELECT value_datetime Rcv, encounter_id FROM obs WHERE concept_id = 165282 AND voided = 0) RDVCV
                  ON RDVCV.encounter_id = VAP.encounter_id
                
                LEFT JOIN (SELECT
                            IF(value_coded IN (1256, 1257, 1259, 164521), 'OUI',
                                IF(value_coded IN (1107, 1260, 160121), 'NON', NULL)) SousARV,
                            encounter_id,
                            person_id
                          FROM obs o
                          WHERE concept_id = 1255 and o.voided = 0) ARV
                  ON ARV.encounter_id = VAP.encounter_id
                LEFT JOIN (SELECT birthdate, FLOOR(DATEDIFF(:fin, birthdate) / 365) age, gender, person_id FROM person) p
                  ON p.person_id = pi.patient_id
              
                LEFT JOIN (SELECT MAX(encounter_datetime) DateAdmission, patient_id, encounter_id FROM encounter
                          WHERE encounter_type = 1  and voided = 0 AND encounter_datetime <= :fin
                                AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                          GROUP BY patient_id) I
                  ON I.patient_id = pi.patient_id
                
                LEFT JOIN (SELECT value_datetime DateDebutARV, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id
                      AND concept_id IN (164588, 165032, 159599) AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) IARV
                  ON IARV.person_id = pi.patient_id
                
                /* update yakro 16-05-2023, Ajout de Type de population */
                LEFT JOIN (SELECT value_text PopHautRisque, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 164497 and o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) HR2
                  ON HR2.person_id= pi.patient_id
                LEFT JOIN
                (
                  SELECT
                            IF(value_coded = 160578, 'HSH',
                                IF(value_coded = 1066, 'POP GENERALE',
                                  IF(value_coded = 160579, 'PS',
                                    IF(value_coded = 105, 'UD',
                            IF(value_coded = 164770, 'Population Carcerale',
                              IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 160581 AND o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id
                ) HR1 ON HR1.person_id = pi.patient_id
              LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
                        IF(value_coded = 1065, 'OUI', NULL)) PopGen, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 165013 and o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) HR3
                    ON HR3.person_id = pi.patient_id    
              /* Fin update yakro 17-05-2023*/	
              
              /* Annulé pour cause de ralentissment le 18 Mars 2021
                  LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelPere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164464 and o.voided = 0) PereCel
                  ON PereCel.encounter_datetime = I.DateAdmission and PereCel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelPere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164463 and o.voided = 0) PereTel
                  ON PereTel.encounter_datetime = I.DateAdmission and PereTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelMere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164466 and o.voided = 0) MereCel
                  ON MereCel.encounter_datetime = I.DateAdmission and MereCel.person_id = I.patient_id 
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelMere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164465 and o.voided = 0) MereTel
                  ON MereTel.encounter_datetime = I.DateAdmission and MereTel.person_id = I.patient_id 
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelTuteur FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164472 and o.voided = 0) TutTel
                  ON TutTel.encounter_datetime = I.DateAdmission and TutTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelTuteur FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164473 and o.voided = 0) TutCel
                  ON TutCel.encounter_datetime = I.DateAdmission and TutCel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelPeronneSoutien FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 160642 and o.voided = 0) SoutTel
                  ON SoutTel.encounter_datetime = I.DateAdmission and SoutTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelPeronneSoutien FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164517 and o.voided = 0) SoutCel
                  ON SoutCel.encounter_datetime = I.DateAdmission and SoutCel.person_id = I.patient_id 
              
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelMM FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164500 and o.voided = 0) MMTel
                  ON MMTel.encounter_datetime = I.DateAdmission and MMTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelMM FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164501 and o.voided = 0) MMCel
                  ON MMCel.encounter_datetime = I.DateAdmission and MMCel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text ville FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164448 and o.voided = 0) Vill
                  ON Vill.encounter_datetime = I.DateAdmission and Vill.person_id = I.patient_id 
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text village FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164449 and o.voided = 0) villag
                  ON villag.encounter_datetime = I.DateAdmission and villag.person_id = I.patient_id 
              
                  LEFT JOIN (SELECT encounter_datetime, person_id, value_text quatier FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 163617 and o.voided = 0) quar
                  ON quar.encounter_datetime = I.DateAdmission and quar.person_id = I.patient_id 
                */	
                
              LEFT JOIN (SELECT DateDerniereDispensation, MD.person_id, nombreJourTTT, RegimeDispensation, DateFinTrai, ADDDATE(DateFinTrai, INTERVAL 28 DAY) Date90JoursApresRupture
              
                  FROM (SELECT MAX(obs_datetime) DateDernierRegime, person_id FROM obs WHERE obs_datetime <= :fin AND concept_id = 165033 AND voided = 0 GROUP BY person_id) MR
                  LEFT JOIN (SELECT value_datetime DateDerniereDispensation, person_id FROM obs WHERE concept_id = 165010 AND voided = 0) MD
                ON MR.person_id = MD.person_id AND MR.DateDernierRegime = MD.DateDerniereDispensation
              
                LEFT JOIN (SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0) J ON
                J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
              
                LEFT JOIN (SELECT person_id, value_datetime DateFinTrai, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0) JD
                ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
              
                LEFT JOIN (SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                                (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                                (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                            WHERE c.concept_id = o.value_coded ) R
                            ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id) D
                ON D.person_id = pi.patient_id
              
              WHERE
                pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin
                                                AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                AND voided = 0)
                AND pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 164595 AND value_datetime BETWEEN DateAdmission AND :fin
                                                    AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                    AND voided = 0)
                AND pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 165068 AND value_datetime BETWEEN DateAdmission AND :fin
                                                    AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                    AND voided = 0)
                
                AND pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 163511 AND value_datetime <= :fin
                                                AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                AND voided = 0)
                                
                AND DateRDV IS NOT NULL
                AND DateRDV > DateDerniereVisiteAvantPeriode
                AND ADDDATE(DateRDV, INTERVAL 29 DAY) > :debut
              GROUP BY NumeroPatient
              ORDER BY DateRDV """ )
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 11 : Patients attendus en pharmacie au cours du mois
# ══════════════════════════════════════════════════════════════════════════════

def q_patientattendupharma(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                Identifiant,
                UPID,
                DateAdmission,
                Naissance,
                Age,
                Sexe,
                DateVisite,
                DateDerniereDispensation,
                DateFinTraitement,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode
              FROM
                (
                  SELECT
                    patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
                  FROM
                    patient_identifier i, person p
                  WHERE
                    p.person_id = i.patient_id AND
                    i.voided = 0 AND i.preferred = 1 AND i.identifier_type = 3
                ) pi
                LEFT JOIN
                (
                  SELECT identifier UPId, patient_id
                  FROM patient_identifier 
                  WHERE identifier_type =6 and voided=0 
                ) patient_UPID ON patient_UPID.patient_id = pi.patient_id
                INNER JOIN
                (
                  SELECT
                    DateAdmission, e.patient_id, encounter_id
                  FROM
                    (
                      SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter
                      WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin AND location_id = :location_id GROUP BY patient_id
                    ) FI,
                    (
                      SELECT patient_id, encounter_datetime, encounter_id FROM encounter 
                      WHERE encounter_type = 1 AND voided = 0 AND location_id = :location_id
                    ) e
                  WHERE
                    FI.DateAdmission = e.encounter_datetime
                    AND FI.patient_id = e.patient_id
                  GROUP BY patient_id
                ) I ON pi.patient_id = I.patient_id
                LEFT JOIN (
                  SELECT MAX(value_datetime) DateFinTraitement, person_id FROM obs o
                  WHERE concept_id = 165040 and o.voided = 0 AND value_datetime <= :fin GROUP BY person_id
                ) RDV ON pi.patient_id = RDV.person_id
                LEFT JOIN (
                  SELECT encounter_datetime DateVisiteAvantPeriode, patient_id, e.encounter_id, o.value_datetime DateRDVDerniereVisite
                  FROM encounter e, obs o 
                  WHERE o.encounter_id = e.encounter_id AND encounter_type = 19
                    AND o.concept_id = 165040 and o.voided = 0 AND o.value_datetime <= :fin
                    AND e.location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                ) VAP ON VAP.patient_id = pi.patient_id
                INNER JOIN (
                  SELECT MAX(encounter_datetime) DateDerniereDispensation, patient_id FROM encounter
                  WHERE encounter_type = 19 and voided = 0 AND
                    location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                    AND encounter_datetime < :debut GROUP BY patient_id
                ) DDV ON VAP.patient_id = DDV.patient_id AND VAP.DateVisiteAvantPeriode = DDV.DateDerniereDispensation
                LEFT JOIN (
                  SELECT encounter_datetime DateVisite, patient_id, encounter_id FROM encounter 
                  WHERE encounter_type = 19 AND
                    location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                    AND encounter_datetime BETWEEN :debut AND :fin
                ) dvisite ON dvisite.patient_id = pi.patient_id
                LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
                LEFT JOIN (
                  SELECT person_id, value_datetime FROM obs
                  WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id
                ) Transf ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
                LEFT JOIN (
                  SELECT person_id, value_datetime FROM obs 
                  WHERE concept_id = 165068 AND value_datetime <= :fin AND voided = 0
                ) ArretVolontaire ON ArretVolontaire.person_id = pi.patient_id AND (ArretVolontaire.value_datetime BETWEEN I.DateAdmission AND :fin)
              WHERE
                Transf.person_id IS NULL
                AND Deces.person_id IS NULL
                AND ArretVolontaire.person_id IS NULL
                AND DateFinTraitement <= :fin
                AND ADDDATE(DateFinTraitement, INTERVAL 28 DAY) >= :debut
              GROUP BY Identifiant
              ORDER BY DateFinTraitement """ )
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 12 : File Active au cours de la semaine
# ══════════════════════════════════════════════════════════════════════════════

def q_fileactivehebdo(d, f, ctx, mois_annee):
    sql = text("""SELECT
              :nom_region   AS Region,
              :nom_district AS District,
              :nom_site    AS Site,
              I.patient_id,
              Identifiant,
              UPID,
              UPIDdate,
              I.DateAdmission,
              NULL DateEnrolementSoin,
              Sexe,
              Naissance,
              Age,
              LastVIHDate,
              TypeVih,
              V.DateDerniereVisite DateDernierePrescription,
              D.DateDerniereDispensation,
              D.nombreJourTTT NbreJourTraitement,
              DernierRegimePrescrit,
              RegimeDispensation DernierRegimeDispense,
              DateARV DateInitiation,
              DateFinTraitement,
              StatutCTX,  DerniereLigneTherapeutique,
              Poids, Taille, SoinsDiff,
               /*Debut Revue 17 05 2023 Yakro, Ajout de 02 colonne: Pop Haut risque et Type de population*/
               PopGen as PopHautVulnerable, 
               IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
               :location_id as location_id,
               :fin AS periode,
               :mois_annee AS periodecode
            FROM
              (SELECT
                 patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
               FROM
                 patient_identifier i, person p
               WHERE
                 p.person_id = i.patient_id AND
                 i.voided = 0 AND preferred = 1 AND i.identifier_type = 3
              ) pi
              
            /* Insertion code UPID au listing */
              LEFT JOIN
              (
                SELECT
                    identifier UPID, date_created UPIDdate, patient_id
                FROM
                     patient_identifier 
                WHERE 
            identifier_type =6 and voided=0 )
            patient_UPID ON patient_UPID.patient_id = pi.patient_id
                            
            /* Fin Insertion code UPID au listing */
            
              INNER JOIN
              (
                SELECT
                  DateAdmission, e.patient_id, encounter_id
                FROM
                  (
                    SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter
                    WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin AND location_id = :location_id GROUP BY patient_id) FI,
                  (SELECT patient_id, encounter_datetime, encounter_id FROM encounter WHERE encounter_type = 1 AND voided = 0 AND location_id = :location_id) e
                WHERE
                  FI.DateAdmission = e.encounter_datetime
                  AND FI.patient_id = e.patient_id
                GROUP BY patient_id
              ) I ON pi.patient_id = I.patient_id
            
            /* update yakro 16-05-2023*/
            
            LEFT JOIN (SELECT value_text PopHautRisque, encounter_id FROM obs WHERE concept_id = 164497 and voided = 0) HR2
                 ON HR2.encounter_id= I.encounter_id
              LEFT JOIN
              (
                SELECT
                           IF(value_coded = 160578, 'HSH',
                              IF(value_coded = 1066, 'POP GENERALE',
                                IF(value_coded = 160579, 'PS',
                                   IF(value_coded = 105, 'UD',
            							IF(value_coded = 164770, 'Population Carcerale',
            								IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, encounter_id FROM obs WHERE concept_id = 160581 AND voided = 0
              ) HR1 ON HR1.encounter_id = I.encounter_id
            LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
            					IF(value_coded = 1065, 'OUI', NULL)) PopGen, encounter_id from obs where concept_id = 165013 and voided = 0) HR3
            			ON HR3.encounter_id = I.encounter_id		
            /* Fin update yakro 16-05-2023*/
            
            
              LEFT JOIN
              (
                SELECT
                  encounter_id, E.patient_id, DateDerniereVisite
                FROM
                  encounter E,
                  (
                    SELECT
                      patient_id, MAX(encounter_datetime) DateDerniereVisite
                    FROM encounter
                    WHERE
                      encounter_datetime <= :fin AND encounter_type = 2 AND location_id = :location_id AND voided = 0 GROUP BY patient_id
                  ) LE
                WHERE E.patient_id = LE.patient_id AND E.encounter_datetime = LE.DateDerniereVisite AND E.encounter_type = 2 AND E.voided = 0
              ) V ON pi.patient_id = V.patient_id
              
              LEFT JOIN
              (
                SELECT
                  DateDerniereDispensation,
                  MD.person_id,
                  nombreJourTTT,
                  RegimeDispensation,
                  DateRuptureARV DateFinTraitement,
                  ADDDATE(DateRuptureARV, INTERVAL 28 DAY) DateXJoursApresRupture
            
            /*début modification 07-07-2021- GNAZERE & BOGUI*/
                FROM
                  (SELECT
                      MAX(obs_datetime) DateDernierRegime, person_id
                    FROM obs
                    WHERE obs_datetime <= :fin AND concept_id = 165033 AND voided = 0 GROUP BY person_id) MR
                  LEFT JOIN 
                  (
                    SELECT
                      value_datetime DateDerniereDispensation, person_id
                    FROM obs
                    WHERE concept_id = 165010 AND voided = 0
                  ) MD ON MR.person_id = MD.person_id AND MR.DateDernierRegime = MD.DateDerniereDispensation
                  LEFT JOIN
                  (
                    SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0
                  ) J ON J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
                  
                 LEFT JOIN
                      (
                        SELECT person_id, value_datetime DateRuptureARV, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0
                      ) JD ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
                  LEFT JOIN
                          (
                            SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                              (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                              (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                            WHERE
                              c.concept_id = o.value_coded
                          ) R
                      ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id
              ) D ON D.person_id = pi.patient_id
            /*Fin Modification
             Debut Ajout ligne thérapeutique DERICK */
              LEFT JOIN
              (
                SELECT encounter_id, value_coded, 
            		IF (value_coded = 164730, "Ligne 1",
                        IF (value_coded = 164732, "Ligne 2",
                            IF (value_coded = 164734, "Ligne 3", ""))) DerniereLigneTherapeutique 
                FROM obs
                WHERE concept_id = 164767 AND voided = 0
              ) LigneTherapeutique
                ON LigneTherapeutique.encounter_id = V.encounter_id
            /* Fin Ajout ligne thérapeutique DERICK */
            
            /* Debut Ajout POIDS DERICK*/
              LEFT JOIN
              (
                SELECT encounter_id, value_numeric Poids
                FROM obs
                WHERE concept_id = 5089 AND voided = 0
              ) PoidsDerniereVisite
                ON PoidsDerniereVisite.encounter_id = V.encounter_id
            /* Fin Ajout POIDS DERICK */

             LEFT JOIN
              (
                SELECT encounter_id, value_numeric Taille
                FROM obs
                WHERE concept_id = 5090 AND voided = 0
              ) TailleDerniereVisite
                ON TailleDerniereVisite.encounter_id = V.encounter_id
            
            /* Debut Modification 29/03/2022 TypeVih KONATE*/
            
              LEFT JOIN (SELECT o.person_id, MAX(encounter_datetime) LastVIHDate
                         FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND
                                                           concept_id = 163623 AND encounter_type = 8 AND encounter_datetime <= :fin AND e.location_id = :location_id AND e.voided = 0 GROUP BY person_id) VIHd
                ON VIHd.person_id = V.patient_id
            
            
            LEFT JOIN
            (
              SELECT o.person_id, encounter_datetime, patient_id,
              IF(value_coded = 164453, 'Non précisé',
                 IF(value_coded = 164452, 'VIH 1 + 2',
                   IF(value_coded = 164450, 'VIH 1',
                      IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVih
            FROM
            encounter e, obs o
            WHERE e.encounter_id = o.encounter_id and encounter_type = 8 AND encounter_datetime <= :fin and o.concept_id = 163623 and o.voided=0
            )BioTypeVih ON BioTypeVih.person_id = VIHd.person_id and BioTypeVih.encounter_datetime = VIHd.LastVIHDate
            /*Fin Modification- 30/03/2022 TypeVih KONATE */
            
            
            LEFT JOIN
            (
              SELECT max(encounter_datetime), patient_id,
              IF(value_coded = 164450, 'VIH1',
                 IF(value_coded = 164451, 'VIH2',
                   IF(value_coded = 164452, 'VIH1+2', Null))) AdminTypeVih
            FROM
            encounter, obs
            WHERE encounter.encounter_id = obs.encounter_id and encounter_type = 1 AND encounter_datetime<= :fin and obs.concept_id = 163623 and encounter.voided=0
            GROUP BY patient_id
            )AdminLTypeVih ON AdminLTypeVih.patient_id = pi.patient_id
            
            /* Fin  Si pas de bilan avec type de VIH BAKAN*/
            
            
            LEFT JOIN
              (
                SELECT c.name DernierRegimePrescrit, encounter_id FROM obs o
                  LEFT JOIN concept_name c
                    ON c.concept_id = o.value_coded
                WHERE o.concept_id = 162240 AND o.voided = 0
              ) R
                ON R.encounter_id = V.encounter_id
            
              LEFT JOIN (SELECT value_coded, person_id, encounter_id FROM obs WHERE concept_id = 1255 AND voided = 0) TTT
                ON TTT.encounter_id = V.encounter_id
            
              LEFT JOIN (
                          SELECT IF(value_coded = 164506, 'Sans traitement CTX',
                                    IF(value_coded = 164508, 'Début ou reprise',
                                       IF(value_coded = 164507, 'En cours', NULL))) StatutCTX , encounter_id FROM obs WHERE concept_id IN (164773,164505) AND voided = 0
                        ) CTX
                ON CTX.encounter_id = V.encounter_id
              /*-------------------Soins différenciés--------------*/
              LEFT JOIN (
                     SELECT 
                      IF(value_coded = 163581, 'NA',
                       IF(value_coded = 165056, 'Dispensation accélérée des ARV',
                         IF(value_coded = 165057, 'Groupe d auto-support patients stables',
                        IF(value_coded = 165058, 'Dispensation de 6 mois d ARV',
                          IF(value_coded = 165059, 'Groupe d adhérence commnautaire',
                            IF(value_coded = 165060, 'Modèle de distribution communautaire des ARV de proximité',
                              IF(value_coded = 165061, 'Autres Modèle', NULL))))))) SoinsDiff, encounter_id FROM obs WHERE concept_id = 165063 and voided=0
                    ) sdf
                ON sdf.encounter_id = V.encounter_id
              /*-------------------Soins différenciés--------------*/
              
              LEFT JOIN (SELECT IF(value_coded = 1256, 'Début',
                                   IF(value_coded = 1257, 'En cours',
                                      IF(value_coded = 1260, 'Arrêt Traitement',
                                         IF(value_coded = 1259, 'Modification',
                                            IF(value_coded = 1107, 'Aucun',
            									IF(value_coded = 164521, 'Reprise',
            										IF(value_coded = 160121, 'Arrêt Traitement', NULL))))))) StatutARV, encounter_id FROM obs WHERE concept_id = 1255 and voided = 0) SARV
                ON SARV.encounter_id = V.encounter_id
              
            	LEFT JOIN (SELECT value_datetime DateARV, person_id, e.encounter_id FROM obs o, encounter e
                WHERE e.encounter_id = o.encounter_id AND concept_id IN (164588, 165032, 159599) AND o.voided = 0 AND encounter_type = 1 AND value_datetime <= :fin GROUP BY person_id) IARV
                ON IARV.person_id = I.patient_id
            	
              LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
              LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id) Transf
                ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
            LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 165068 AND voided = 0 AND location_id = :location_id) Arret
                ON Arret.person_id = pi.patient_id AND (Arret.value_datetime BETWEEN I.DateAdmission AND :fin)
            
            	LEFT JOIN (SELECT person_id, value_datetime FROM obs WHERE concept_id = 163511 AND voided = 0 AND location_id = :location_id) Negatif
                ON Negatif.person_id = pi.patient_id AND (Negatif.value_datetime BETWEEN I.DateAdmission AND :fin)
            																										  
            
            WHERE
              Transf.person_id IS NULL AND Deces.person_id IS NULL and  Arret.person_id IS NULL and  Negatif.person_id IS NULL and DateDerniereDispensation IS NOT NULL
              AND
              (
                (
                  (TTT.value_coded IS NULL OR TTT.value_coded NOT IN (1260,1107))
                  AND (DateDerniereDispensation IS NOT NULL)
                  AND (DateXJoursApresRupture >= :fin)
            	  AND SARV.StatutARV<> 'Aucun' AND SARV.StatutARV<> 'Arrêt Traitement'
            	  AND IARV.DateARV IS NOT NULL
                )
                OR
                (
                  DateDerniereDispensation IS NULL AND DateAdmission BETWEEN DATE(CONCAT_WS('-', YEAR(:fin), MONTH(:fin), '01')) AND :fin
                )
              )
            GROUP BY pi.patient_id """)
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 13 : patients attendus au cours de la semaine
# ══════════════════════════════════════════════════════════════════════════════

def q_patientattenduhebdo(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                NumeroPatient,
                gender,
                birthdate,
                age,
                DATE(DateAdmission) DateAdmission,
                NULL AS DateEnrolementSoin,
                DATE(DateDerniereVisiteAvantPeriode) DateDerniereVisite,
                DATE(DateRDV)        DateRDV,
                DATE(DateVisite)     DateVisiteEffective,
                SousARV,
                DateDebutARV,
                DerniereChargeVirale,
                DateDerniereCV,
                CD4Nombre,
                regimeprescrit,
                NJTTT.nbreJourTTT as nbrePrescit,
                Grossesse.enCours as GrossesseEnCours,
                Allaitement.enCours as AllaitementEnCours,
                TypeVIH,
                Rcv,
                UPID,  
                PopGen as PopHautVulnerable, 
                IF(HR1.PopHautRisque = 'Autres', CONCAT('Autres: ', HR2.PopHautRisque), HR1.PopHautRisque) TypePopulation,
                nombreJourTTT,
                D.DateFinTrai AS DateFinTraitement,
                DateDerniereDispensation,
                RegimeDispensation,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode 
              
              FROM (SELECT identifier NumeroPatient, patient_id FROM patient_identifier where preferred=1) pi  
                
              /* Insertion code UPID au listing */ 
                LEFT JOIN
                (
                SELECT
                      identifier UPId, patient_id
                FROM
                      patient_identifier
                WHERE
                      identifier_type =6 and voided = 0)
                      patient_UPID ON patient_UPID.patient_id = pi.patient_id          
              
              /* Fin Insertion code UPID au listing */
              
              LEFT JOIN (SELECT MAX(value_datetime) DateRDV, person_id FROM obs o
                            WHERE concept_id = 5096 and o.voided = 0 AND value_datetime <= :fin GROUP BY person_id) RDV
                  ON pi.patient_id = RDV.person_id
                
                
                LEFT JOIN (SELECT Max(encounter_datetime) DateVisite, patient_id, encounter_id FROM encounter WHERE encounter_type = 2 and voided = 0 AND
                                location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)
                                AND encounter_datetime BETWEEN :debut AND :fin GROUP BY patient_id) e
                  ON pi.patient_id = e.patient_id 
                
              /* 
                
                  LEFT JOIN (SELECT MAX(value_datetime) DateRDV, person_id, patient_id FROM obs o, encounter e
                            WHERE o.encounter_id = e.encounter_id and o.concept_id = 5096 AND o.value_datetime <= :fin and e.encounter_datetime > :fin and e.encounter_type = 2 and e.voided = 0 GROUP BY person_id ) RDV
                  ON pi.patient_id = RDV.person_id
              
                */
                LEFT JOIN (SELECT encounter_datetime DateVisiteAvantPeriode, patient_id, e.encounter_id, o.value_datetime DateRDVDerniereVisite
                          FROM encounter e, obs o WHERE o.encounter_id = e.encounter_id AND encounter_type = 2
                            AND o.concept_id = 5096 and o.voided = 0 AND o.value_datetime <= :fin
                              AND e.location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)) VAP
                  ON VAP.patient_id = pi.patient_id
                
                INNER JOIN (SELECT MAX(encounter_datetime) DateDerniereVisiteAvantPeriode, patient_id FROM encounter
                          WHERE encounter_type = 2 and voided = 0 AND
                                location_id IN (SELECT location_id
                                                FROM location
                                                WHERE location_id = :location_id OR parent_location = :location_id)
                                AND encounter_datetime < :debut GROUP BY patient_id) DDV
                        
                  ON VAP.patient_id = DDV.patient_id AND VAP.DateVisiteAvantPeriode = DDV.DateDerniereVisiteAvantPeriode
                
                /**/
                LEFT JOIN (SELECT value_numeric CD4Nombre, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id
                      AND concept_id=5497 AND encounter_type = 1 AND o.voided = 0) cd
                  ON cd.person_id = pi.patient_id
                
                
                LEFT JOIN (SELECT c.name regimeprescrit, encounter_id FROM obs o LEFT JOIN concept_name c
                          ON c.concept_id = o.value_coded   WHERE o.concept_id = 162240 and o.voided = 0) Reg
                          ON Reg.encounter_id = VAP.encounter_id
                
                      
                LEFT JOIN (SELECT value_numeric nbreJourTTT, encounter_id FROM obs WHERE concept_id = 164590 and voided = 0) NJTTT
                  ON NJTTT.encounter_id = VAP.encounter_id
              
                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                    IF(value_coded = 1066, 'Non',NULL)) enCours, encounter_id FROM obs WHERE concept_id = 5272 and voided = 0) Grossesse
                  ON Grossesse.encounter_id = VAP.encounter_id
                
                LEFT JOIN (SELECT IF(value_coded = 1065, 'Oui',
                                    IF(value_coded = 1066, 'Non',NULL)) enCours, encounter_id FROM obs WHERE concept_id = 164764 and voided = 0) Allaitement
                          ON Allaitement.encounter_id = VAP.encounter_id
              LEFT JOIN(SELECT
                      IF(value_coded = 164453, 'Non précisé',
                      IF(value_coded = 164452, 'VIH 1+2',
                        IF(value_coded = 164450, 'VIH 1',
                          IF(value_coded = 164451, 'VIH 2', NULL)))) TypeVIH, o.person_id
                    FROM obs o, (SELECT MAX(obs_datetime) MaxTypeVIHDate, person_id FROM obs WHERE voided = 0 AND concept_id = 163623 GROUP BY person_id) LT
                      WHERE o.concept_id = 163623 AND o.voided = 0 AND o.person_id = LT.person_id AND MaxTypeVIHDate = o.obs_datetime
                        ) TV ON TV.person_id = pi.patient_id
              
              /*
              
                */
              
                LEFT JOIN (SELECT person_id, MAX(encounter_datetime) DateDerniereCV
                          FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8
                                AND encounter_datetime <= :fin AND concept_id = 856 and o.voided = 0 GROUP BY person_id) DCV
                  ON pi.patient_id = DCV.person_id
              
                LEFT JOIN (SELECT person_id, encounter_datetime, value_numeric DerniereChargeVirale
                          FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 8 AND concept_id = 856 and o.voided = 0) LCV
                  ON DCV.person_id = LCV.person_id AND LCV.encounter_datetime = DCV.DateDerniereCV
              
              LEFT JOIN (SELECT value_datetime Rcv, encounter_id FROM obs WHERE concept_id = 165282 AND voided = 0) RDVCV
                  ON RDVCV.encounter_id = VAP.encounter_id
                
                LEFT JOIN (SELECT
                            IF(value_coded IN (1256, 1257, 1259, 164521), 'OUI',
                                IF(value_coded IN (1107, 1260, 160121), 'NON', NULL)) SousARV,
                            encounter_id,
                            person_id
                          FROM obs o
                          WHERE concept_id = 1255 and o.voided = 0) ARV
                  ON ARV.encounter_id = VAP.encounter_id
                LEFT JOIN (SELECT birthdate, FLOOR(DATEDIFF(:fin, birthdate) / 365) age, gender, person_id FROM person) p
                  ON p.person_id = pi.patient_id
              
                LEFT JOIN (SELECT MAX(encounter_datetime) DateAdmission, patient_id, encounter_id FROM encounter
                          WHERE encounter_type = 1  and voided = 0 AND encounter_datetime <= :fin
                                AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                          GROUP BY patient_id) I
                  ON I.patient_id = pi.patient_id
                
                LEFT JOIN (SELECT value_datetime DateDebutARV, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id
                      AND concept_id IN (164588, 165032, 159599) AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) IARV
                  ON IARV.person_id = pi.patient_id
                
                /* update yakro 16-05-2023, Ajout de Type de population */
                LEFT JOIN (SELECT value_text PopHautRisque, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 164497 and o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) HR2
                  ON HR2.person_id= pi.patient_id
                LEFT JOIN
                (
                  SELECT
                            IF(value_coded = 160578, 'HSH',
                                IF(value_coded = 1066, 'POP GENERALE',
                                  IF(value_coded = 160579, 'PS',
                                    IF(value_coded = 105, 'UD',
                            IF(value_coded = 164770, 'Population Carcerale',
                              IF(value_coded = 164052, 'Autres',NULL)))))) PopHautRisque, value_coded, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 160581 AND o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id
                ) HR1 ON HR1.person_id = pi.patient_id
              LEFT JOIN ( SELECT IF(value_coded = 1066, 'NON',
                        IF(value_coded = 1065, 'OUI', NULL)) PopGen, person_id FROM obs o, encounter e WHERE o.encounter_id = e.encounter_id and concept_id = 165013 and o.voided = 0 AND encounter_type = 1 AND o.voided = 0 GROUP BY person_id) HR3
                    ON HR3.person_id = pi.patient_id    
              /* Fin update yakro 17-05-2023*/	
              
              /* Annulé pour cause de ralentissment le 18 Mars 2021
                  LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelPere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164464 and o.voided = 0) PereCel
                  ON PereCel.encounter_datetime = I.DateAdmission and PereCel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelPere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164463 and o.voided = 0) PereTel
                  ON PereTel.encounter_datetime = I.DateAdmission and PereTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelMere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164466 and o.voided = 0) MereCel
                  ON MereCel.encounter_datetime = I.DateAdmission and MereCel.person_id = I.patient_id 
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelMere FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164465 and o.voided = 0) MereTel
                  ON MereTel.encounter_datetime = I.DateAdmission and MereTel.person_id = I.patient_id 
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelTuteur FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164472 and o.voided = 0) TutTel
                  ON TutTel.encounter_datetime = I.DateAdmission and TutTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelTuteur FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164473 and o.voided = 0) TutCel
                  ON TutCel.encounter_datetime = I.DateAdmission and TutCel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelPeronneSoutien FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 160642 and o.voided = 0) SoutTel
                  ON SoutTel.encounter_datetime = I.DateAdmission and SoutTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelPeronneSoutien FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164517 and o.voided = 0) SoutCel
                  ON SoutCel.encounter_datetime = I.DateAdmission and SoutCel.person_id = I.patient_id 
              
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text TelMM FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164500 and o.voided = 0) MMTel
                  ON MMTel.encounter_datetime = I.DateAdmission and MMTel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text CelMM FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164501 and o.voided = 0) MMCel
                  ON MMCel.encounter_datetime = I.DateAdmission and MMCel.person_id = I.patient_id 
                
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text ville FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164448 and o.voided = 0) Vill
                  ON Vill.encounter_datetime = I.DateAdmission and Vill.person_id = I.patient_id 
              
                LEFT JOIN (SELECT encounter_datetime, person_id, value_text village FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 164449 and o.voided = 0) villag
                  ON villag.encounter_datetime = I.DateAdmission and villag.person_id = I.patient_id 
              
                  LEFT JOIN (SELECT encounter_datetime, person_id, value_text quatier FROM obs o, encounter e WHERE e.encounter_id = o.encounter_id AND encounter_type = 1 and concept_id = 163617 and o.voided = 0) quar
                  ON quar.encounter_datetime = I.DateAdmission and quar.person_id = I.patient_id 
                */	
                
              LEFT JOIN (SELECT DateDerniereDispensation, MD.person_id, nombreJourTTT, RegimeDispensation, DateFinTrai, ADDDATE(DateFinTrai, INTERVAL 28 DAY) Date90JoursApresRupture
              
                  FROM (SELECT MAX(obs_datetime) DateDernierRegime, person_id FROM obs WHERE obs_datetime <= :fin AND concept_id = 165033 AND voided = 0 GROUP BY person_id) MR
                  LEFT JOIN (SELECT value_datetime DateDerniereDispensation, person_id FROM obs WHERE concept_id = 165010 AND voided = 0) MD
                ON MR.person_id = MD.person_id AND MR.DateDernierRegime = MD.DateDerniereDispensation
              
                LEFT JOIN (SELECT person_id, value_numeric nombreJourTTT, obs_datetime FROM obs WHERE concept_id = 165011 AND voided = 0) J ON
                J.obs_datetime = MD.DateDerniereDispensation AND J.person_id = MD.person_id
              
                LEFT JOIN (SELECT person_id, value_datetime DateFinTrai, obs_datetime FROM obs WHERE concept_id = 165040 AND voided = 0) JD
                ON JD.obs_datetime = MD.DateDerniereDispensation AND JD.person_id = MD.person_id
              
                LEFT JOIN (SELECT o.person_id, c.name RegimeDispensation, obs_datetime FROM
                                (SELECT person_id, concept_id, value_coded, obs_datetime FROM obs WHERE concept_id = 165033 AND voided = 0) o,
                                (SELECT concept_id, name  FROM concept_name WHERE /*locale_preferred = 1 AND*/ LENGTH(name) <= 15/**/) c
                            WHERE c.concept_id = o.value_coded ) R
                            ON R.obs_datetime = MD.DateDerniereDispensation AND R.person_id = MD.person_id) D
                ON D.person_id = pi.patient_id
              
              WHERE
                pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin
                                                AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                AND voided = 0)
                AND pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 164595 AND value_datetime BETWEEN DateAdmission AND :fin
                                                    AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                    AND voided = 0)
                AND pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 165068 AND value_datetime BETWEEN DateAdmission AND :fin
                                                    AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                    AND voided = 0)
                
                AND pi.patient_id NOT IN
                    (SELECT person_id FROM obs WHERE concept_id = 163511 AND value_datetime <= :fin
                                                AND location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                                                AND voided = 0)
                                
                AND DateRDV IS NOT NULL
                AND DateRDV > DateDerniereVisiteAvantPeriode
                AND ADDDATE(DateRDV, INTERVAL 29 DAY) > :debut
              GROUP BY NumeroPatient
              ORDER BY DateRDV """ )
    return sql, _base_params(d, f, ctx, mois_annee)

# ══════════════════════════════════════════════════════════════════════════════
# REQUÊTE 14 : patients attendus en pharmacie au cours de la semaine
# ══════════════════════════════════════════════════════════════════════════════

def q_patientattendupharmahebdo(d, f, ctx, mois_annee):
    sql = text("""SELECT
                :nom_region   AS Region,
                :nom_district AS District,
                :nom_site    AS Site,
                Identifiant,
                UPID,
                DateAdmission,
                Naissance,
                Age,
                Sexe,
                DateVisite,
                DateDerniereDispensation,
                DateFinTraitement,
                :location_id as location_id,
                :fin AS periode,
                :mois_annee AS periodecode
              FROM
                (
                  SELECT
                    patient_id, identifier Identifiant, gender Sexe, birthdate Naissance, FLOOR(DATEDIFF(:fin, birthdate)/365.25) AS Age
                  FROM
                    patient_identifier i, person p
                  WHERE
                    p.person_id = i.patient_id AND
                    i.voided = 0 AND i.preferred = 1 AND i.identifier_type = 3
                ) pi
                LEFT JOIN
                (
                  SELECT identifier UPId, patient_id
                  FROM patient_identifier 
                  WHERE identifier_type =6 and voided=0 
                ) patient_UPID ON patient_UPID.patient_id = pi.patient_id
                INNER JOIN
                (
                  SELECT
                    DateAdmission, e.patient_id, encounter_id
                  FROM
                    (
                      SELECT MAX(encounter_datetime) DateAdmission, patient_id FROM encounter
                      WHERE encounter_type = 1 AND voided = 0 AND encounter_datetime <= :fin AND location_id = :location_id GROUP BY patient_id
                    ) FI,
                    (
                      SELECT patient_id, encounter_datetime, encounter_id FROM encounter 
                      WHERE encounter_type = 1 AND voided = 0 AND location_id = :location_id
                    ) e
                  WHERE
                    FI.DateAdmission = e.encounter_datetime
                    AND FI.patient_id = e.patient_id
                  GROUP BY patient_id
                ) I ON pi.patient_id = I.patient_id
                LEFT JOIN (
                  SELECT MAX(value_datetime) DateFinTraitement, person_id FROM obs o
                  WHERE concept_id = 165040 and o.voided = 0 AND value_datetime <= :fin GROUP BY person_id
                ) RDV ON pi.patient_id = RDV.person_id
                LEFT JOIN (
                  SELECT encounter_datetime DateVisiteAvantPeriode, patient_id, e.encounter_id, o.value_datetime DateRDVDerniereVisite
                  FROM encounter e, obs o 
                  WHERE o.encounter_id = e.encounter_id AND encounter_type = 19
                    AND o.concept_id = 165040 and o.voided = 0 AND o.value_datetime <= :fin
                    AND e.location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                ) VAP ON VAP.patient_id = pi.patient_id
                INNER JOIN (
                  SELECT MAX(encounter_datetime) DateDerniereDispensation, patient_id FROM encounter
                  WHERE encounter_type = 19 and voided = 0 AND
                    location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                    AND encounter_datetime < :debut GROUP BY patient_id
                ) DDV ON VAP.patient_id = DDV.patient_id AND VAP.DateVisiteAvantPeriode = DDV.DateDerniereDispensation
                LEFT JOIN (
                  SELECT encounter_datetime DateVisite, patient_id, encounter_id FROM encounter 
                  WHERE encounter_type = 19 AND
                    location_id IN (SELECT location_id FROM location WHERE location_id = :location_id OR parent_location = :location_id)
                    AND encounter_datetime BETWEEN :debut AND :fin
                ) dvisite ON dvisite.patient_id = pi.patient_id
                LEFT JOIN (SELECT person_id FROM obs WHERE concept_id = 1543 AND value_datetime <= :fin AND voided = 0) Deces ON Deces.person_id = pi.patient_id
                LEFT JOIN (
                  SELECT person_id, value_datetime FROM obs
                  WHERE concept_id = 164595 AND voided = 0 AND location_id = :location_id
                ) Transf ON Transf.person_id = pi.patient_id AND (Transf.value_datetime BETWEEN I.DateAdmission AND :fin)
                LEFT JOIN (
                  SELECT person_id, value_datetime FROM obs 
                  WHERE concept_id = 165068 AND value_datetime <= :fin AND voided = 0
                ) ArretVolontaire ON ArretVolontaire.person_id = pi.patient_id AND (ArretVolontaire.value_datetime BETWEEN I.DateAdmission AND :fin)
              WHERE
                Transf.person_id IS NULL
                AND Deces.person_id IS NULL
                AND ArretVolontaire.person_id IS NULL
                AND DateFinTraitement <= :fin
                AND ADDDATE(DateFinTraitement, INTERVAL 28 DAY) >= :debut
              GROUP BY Identifiant
              ORDER BY DateFinTraitement """ )
    return sql, _base_params(d, f, ctx, mois_annee)