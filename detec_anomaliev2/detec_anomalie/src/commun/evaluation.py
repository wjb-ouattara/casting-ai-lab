import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score


TAUX_VISES = (0.01, 0.05)


# seuil sur val_ok
def seuil_fausses_alarmes(scores_saines, taux):
    scores_saines = np.asarray(scores_saines, dtype=np.float64)
    return float(np.quantile(scores_saines, 1.0 - taux, method="higher"))


# taux au seuil
def taux_au_seuil(defectueuses, scores, seuil):
    predites = scores >= seuil
    vrais_positifs = int((predites & defectueuses).sum())
    faux_positifs = int((predites & ~defectueuses).sum())
    faux_negatifs = int((~predites & defectueuses).sum())
    vrais_negatifs = int((~predites & ~defectueuses).sum())
    rappel = vrais_positifs / (vrais_positifs + faux_negatifs)
    fausses_alarmes = faux_positifs / (faux_positifs + vrais_negatifs)
    precision = 0.0
    if vrais_positifs + faux_positifs > 0:
        precision = vrais_positifs / (vrais_positifs + faux_positifs)
    f1 = 0.0
    if precision + rappel > 0:
        f1 = 2 * precision * rappel / (precision + rappel)
    return {"rappel": rappel, "fausses_alarmes": fausses_alarmes, "precision": precision, "f1": f1,
            "defauts_rates": faux_negatifs, "saines_en_alerte": faux_positifs}


def scores_par_groupe(tableau):
    groupes = []
    for _, groupe in tableau.groupby("group_id"):
        groupes.append(groupe["score"].to_numpy(dtype=np.float64))
    return groupes


def tirer_groupes(groupes, generateur):
    indices = generateur.integers(0, len(groupes), len(groupes))
    tirage = []
    for indice in indices:
        tirage.append(groupes[indice])
    return np.concatenate(tirage)


# bootstrap par groupe
def intervalles_bootstrap(val_ok, test, tirages=1000, graine=2026):
    generateur = np.random.default_rng(graine)
    groupes_val = scores_par_groupe(val_ok)
    groupes_saines = scores_par_groupe(test[test["label"] == "ok"])
    groupes_defauts = scores_par_groupe(test[test["label"] == "def"])
    resultats = {"auroc": [], "pr_auc": []}
    for taux in TAUX_VISES:
        resultats["rappel " + str(taux)] = []
        resultats["fausses_alarmes " + str(taux)] = []
    for _ in range(tirages):
        val = tirer_groupes(groupes_val, generateur)
        saines = tirer_groupes(groupes_saines, generateur)
        defauts = tirer_groupes(groupes_defauts, generateur)
        defectueuses = np.concatenate([np.zeros(len(saines), bool), np.ones(len(defauts), bool)])
        scores = np.concatenate([saines, defauts])
        resultats["auroc"].append(roc_auc_score(defectueuses, scores))
        resultats["pr_auc"].append(average_precision_score(defectueuses, scores))
        for taux in TAUX_VISES:
            seuil = seuil_fausses_alarmes(val, taux)
            mesure = taux_au_seuil(defectueuses, scores, seuil)
            resultats["rappel " + str(taux)].append(mesure["rappel"])
            resultats["fausses_alarmes " + str(taux)].append(mesure["fausses_alarmes"])
    intervalles = {}
    for nom, valeurs in resultats.items():
        intervalles[nom] = [float(np.nanpercentile(valeurs, 2.5)), float(np.nanpercentile(valeurs, 97.5))]
    return intervalles


# évaluation
def evaluer(val_ok, test, tirages=1000, graine=2026):
    defectueuses = (test["label"] == "def").to_numpy()
    scores = test["score"].to_numpy(dtype=np.float64)
    resultat = {}
    resultat["auroc"] = float(roc_auc_score(defectueuses, scores))
    resultat["pr_auc"] = float(average_precision_score(defectueuses, scores))
    for taux in TAUX_VISES:
        seuil = seuil_fausses_alarmes(val_ok["score"], taux)
        mesure = taux_au_seuil(defectueuses, scores, seuil)
        resultat["seuil " + str(taux)] = seuil
        resultat["rappel " + str(taux)] = mesure["rappel"]
        resultat["fausses_alarmes " + str(taux)] = mesure["fausses_alarmes"]
        resultat["precision " + str(taux)] = mesure["precision"]
        resultat["f1 " + str(taux)] = mesure["f1"]
    resultat["intervalles"] = intervalles_bootstrap(val_ok, test, tirages, graine)
    return resultat
