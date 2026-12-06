"""Analyse, comparaison sur validation et évaluation finale sur test indépendant."""

import json
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss,
                             classification_report, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.tree import DecisionTreeClassifier

from features import FEATURES, extraire_variables
from preparer_donnees import BASE, preparer


def mesurer(modele, X, y):
    p = modele.predict_proba(X)[:, list(modele.classes_).index(1)]
    predictions = (p >= 0.5).astype(int)
    return {
        "exactitude": float(accuracy_score(y, predictions)),
        "precision": float(precision_score(y, predictions, zero_division=0)),
        "rappel": float(recall_score(y, predictions, zero_division=0)),
        "f1": float(f1_score(y, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
    }


def entrainer():
    df, bilan = preparer()
    # 20 % des domaines pour le test ; le test est gardé à part jusqu'à la fin.
    separation = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    dev_idx, test_idx = next(separation.split(df, groups=df.domaine_groupe))
    dev = df.iloc[dev_idx]
    separation_val = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=43)
    train_local, val_local = next(separation_val.split(dev, groups=dev.domaine_groupe))
    train_idx, val_idx = dev_idx[train_local], dev_idx[val_local]
    ensembles = {"apprentissage": train_idx, "validation": val_idx, "test": test_idx}
    for a, b in [(train_idx, val_idx), (train_idx, test_idx), (val_idx, test_idx)]:
        assert set(df.iloc[a].domaine_groupe).isdisjoint(df.iloc[b].domaine_groupe)
    partage = df[["URL", "phishing", "domaine_groupe"]].copy()
    partage["ensemble"] = ""
    description_partage = {}
    for nom, indices in ensembles.items():
        partage.loc[indices, "ensemble"] = nom
        description_partage[nom] = {
            "lignes": len(indices), "domaines": int(df.iloc[indices].domaine_groupe.nunique()),
            "phishing": int(df.iloc[indices].phishing.sum()),
            "legitime": int((df.iloc[indices].phishing == 0).sum()),
        }
    partage.to_csv(BASE / "data" / "repartition.csv", index=False)
    X, y = df[FEATURES], df.phishing
    candidats = {
        "Reference majoritaire": DummyClassifier(strategy="most_frequent"),
        "Arbre profondeur 5": DecisionTreeClassifier(max_depth=5, min_samples_leaf=10, random_state=42),
        "Arbre profondeur 10": DecisionTreeClassifier(max_depth=10, min_samples_leaf=10, random_state=42),
        "Random Forest": RandomForestClassifier(n_estimators=120, max_depth=16,
                                               min_samples_leaf=3, n_jobs=-1, random_state=42),
    }
    comparaison = []
    for nom, modele in candidats.items():
        print(f"Entraînement : {nom}", flush=True)
        modele.fit(X.iloc[train_idx], y.iloc[train_idx])
        mesures = mesurer(modele, X.iloc[val_idx], y.iloc[val_idx])
        comparaison.append({"modele": nom, **mesures,
                            "f1_apprentissage": mesurer(modele, X.iloc[train_idx], y.iloc[train_idx])["f1"]})
        print(f"  F1 validation = {mesures['f1']:.4f}", flush=True)
    comparaison = pd.DataFrame(comparaison).sort_values("f1", ascending=False)
    comparaison.to_csv(BASE / "resultats" / "comparaison_validation.csv", index=False)
    meilleur_nom = comparaison.iloc[0]["modele"]
    # Le choix dépend uniquement de la validation, puis réentraînement sur développement.
    meilleur = clone(candidats[meilleur_nom]).fit(X.iloc[dev_idx], y.iloc[dev_idx])
    test = df.iloc[test_idx].copy()
    test["score_phishing"] = meilleur.predict_proba(X.iloc[test_idx])[:, list(meilleur.classes_).index(1)]
    test["prediction"] = (test.score_phishing >= 0.5).astype(int)
    test["residu"] = test.phishing - test.score_phishing
    test.to_csv(BASE / "resultats" / "predictions_test.csv", index=False)
    final = mesurer(meilleur, X.iloc[test_idx], y.iloc[test_idx])
    matrice = confusion_matrix(test.phishing, test.prediction, labels=[0, 1]).tolist()
    # Sensibilité au protocole : expérience décidée à l'avance, validation seulement.
    sans_https = [c for c in FEATURES if c != "https"]
    ablation = clone(candidats[meilleur_nom]).fit(X.iloc[train_idx][sans_https], y.iloc[train_idx])
    mesures_ablation = mesurer(ablation, X.iloc[val_idx][sans_https], y.iloc[val_idx])
    metadata = {
        "modele": meilleur_nom, "variables": FEATURES, "seuil": 0.5,
        "etiquettes": {"0": "legitime", "1": "phishing"},
        "selection": "F1 phishing sur validation ; test jamais utilisé pour choisir le modèle ou le seuil",
        "partage": description_partage, "domaines_communs": 0,
        "test": final, "matrice_confusion": matrice,
        "rapport_classification": classification_report(test.phishing, test.prediction,
                labels=[0, 1], target_names=["legitime", "phishing"], output_dict=True, zero_division=0),
        "comparaison_validation": comparaison.to_dict(orient="records"),
        "ablation_sans_https_validation": mesures_ablation,
        "proportions_https": df.groupby("phishing").https.mean().to_dict(),
        "parametres": {k: v for k, v in meilleur.get_params().items() if k != "n_jobs"},
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                     "pandas": pd.__version__, "numpy": np.__version__},
        "source": bilan["source_page"], "sha256_csv_brut": bilan["sha256_csv_brut"],
    }
    (BASE / "model").mkdir(exist_ok=True)
    joblib.dump({"modele": meilleur, "variables": FEATURES, "metadata": metadata},
                BASE / "model" / "phishguard.joblib", compress=3)
    (BASE / "resultats" / "metriques.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    # Exemples du test : premiers exemples de chaque classe dans l'ordre du CSV.
    # Ils sont des observations de démonstration, pas une nouvelle évaluation.
    exemples = []
    for classe in [0, 1]:
        for _, ligne in test[test.phishing == classe].head(2).iterrows():
            exemples.append({"url": ligne.URL, "etiquette": int(classe),
                             "prediction": int(ligne.prediction)})
    (BASE / "resultats" / "exemples.json").write_text(
        json.dumps(exemples, ensure_ascii=False, indent=2), encoding="utf-8")
    from graphiques import generer_graphiques
    generer_graphiques(df, df.iloc[train_idx], test, metadata, meilleur)
    print(json.dumps({"meilleur_modele": meilleur_nom, "test": final,
                      "partage": description_partage}, ensure_ascii=False, indent=2), flush=True)
    return metadata


if __name__ == "__main__":
    entrainer()
