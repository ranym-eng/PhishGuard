"""Graphiques Seaborn et Matplotlib utilisés dans le notebook et le rapport."""

from pathlib import Path
import os

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent / ".cache" / "matplotlib"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.calibration import calibration_curve
from sklearn.metrics import ConfusionMatrixDisplay, RocCurveDisplay, PrecisionRecallDisplay
from sklearn.tree import DecisionTreeClassifier, plot_tree

from features import FEATURES

DOSSIER = Path(__file__).resolve().parent / "resultats" / "figures"
COULEURS = ["#147c75", "#d15c44"]


def sauver(nom):
    plt.tight_layout()
    plt.savefig(DOSSIER / nom, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close()


def generer_graphiques(df, train, test, meta, modele):
    DOSSIER.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", font="DejaVu Sans", font_scale=0.95)
    plt.figure(figsize=(8, 4))
    comptes = df.phishing.value_counts().sort_index()
    ax = sns.barplot(x=["Légitime", "Phishing"], y=comptes.values, hue=["Légitime", "Phishing"],
                     palette=COULEURS, legend=False)
    ax.bar_label(ax.containers[0], fmt="%.0f")
    if len(ax.containers) > 1:
        ax.bar_label(ax.containers[1], fmt="%.0f")
    plt.ylabel("Nombre d'URL")
    plt.title("Répartition des classes après nettoyage")
    sauver("01_classes.png")

    echantillon = train.sample(min(20000, len(train)), random_state=42).copy()
    echantillon["classe"] = echantillon.phishing.map({0: "Légitime", 1: "Phishing"})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, variable in zip(axes, ["longueur_url", "longueur_domaine"]):
        sns.boxplot(data=echantillon, x="classe", y=variable, hue="classe", palette=COULEURS,
                    showfliers=False, legend=False, ax=ax, order=["Légitime", "Phishing"],
                    hue_order=["Légitime", "Phishing"])
        ax.set_xlabel("")
        ax.set_title(variable.replace("_", " ").capitalize())
    fig.suptitle("Longueurs selon la classe - apprentissage (valeurs extrêmes masquées)")
    sauver("02_longueurs.png")

    plt.figure(figsize=(10, 8))
    sns.heatmap(train[FEATURES + ["phishing"]].corr(), cmap="vlag", center=0, vmin=-1, vmax=1,
                annot=True, fmt=".2f", square=True, annot_kws={"size": 8})
    plt.title("Corrélations de Pearson - apprentissage uniquement")
    sauver("03_correlations.png")

    plt.figure(figsize=(8, 4))
    tableau = pd.DataFrame(meta["comparaison_validation"])
    sns.barplot(data=tableau, x="f1", y="modele", color="#147c75")
    plt.xlim(0, 1)
    plt.xlabel("F1-score phishing")
    plt.ylabel("")
    plt.title("Choix du modèle sur l'ensemble de validation")
    sauver("04_comparaison.png")

    fig, ax = plt.subplots(figsize=(6, 5))
    ConfusionMatrixDisplay(np.array(meta["matrice_confusion"]),
                           display_labels=["Légitime", "Phishing"]).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.grid(False)
    ax.set_xlabel("Classe prédite")
    ax.set_ylabel("Classe réelle")
    ax.set_title("Matrice de confusion - test indépendant")
    sauver("05_confusion.png")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    RocCurveDisplay.from_predictions(test.phishing, test.score_phishing, ax=axes[0], name="PhishGuard")
    axes[0].plot([0, 1], [0, 1], "--", color="gray")
    axes[0].set_title("Courbe ROC - test")
    PrecisionRecallDisplay.from_predictions(test.phishing, test.score_phishing, ax=axes[1], name="PhishGuard")
    axes[1].set_title("Courbe précision-rappel - test")
    sauver("06_courbes.png")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    petit = test.sample(min(4000, len(test)), random_state=42)
    sns.scatterplot(data=petit, x="score_phishing", y="residu", hue="phishing", alpha=0.25,
                    s=12, palette=COULEURS, ax=axes[0], legend=False)
    axes[0].axhline(0, color="gray", linestyle="--")
    axes[0].set(xlabel="Score de phishing", ylabel="Résidu y - score",
                title="Résidus probabilistes - test")
    sns.histplot(data=test, x="residu", bins=40, color="#147c75", ax=axes[1])
    axes[1].set(xlabel="Résidu y - score", ylabel="Nombre d'URL", title="Distribution des résidus")
    sauver("07_residus.png")

    plt.figure(figsize=(8, 5))
    importances = pd.Series(modele.feature_importances_, index=FEATURES).sort_values()
    importances.plot.barh(color="#147c75")
    plt.xlabel("Importance par réduction d'impureté (association, pas causalité)")
    plt.title("Variables utilisées par le modèle final")
    sauver("08_importances.png")

    fractions, scores = calibration_curve(test.phishing, test.score_phishing, n_bins=10, strategy="uniform")
    plt.figure(figsize=(6, 5))
    plt.plot(scores, fractions, "o-", color="#147c75", label="Modèle")
    plt.plot([0, 1], [0, 1], "--", color="gray", label="Calibration idéale")
    plt.xlabel("Score moyen du modèle")
    plt.ylabel("Fréquence réelle du phishing")
    plt.title("Fiabilité des scores - test")
    plt.legend()
    sauver("09_calibration.png")

    arbre = DecisionTreeClassifier(max_depth=3, min_samples_leaf=10, random_state=42)
    arbre.fit(train[FEATURES], train.phishing)
    plt.figure(figsize=(17, 7))
    plot_tree(arbre, feature_names=FEATURES, class_names=["Légitime", "Phishing"],
              filled=True, rounded=True, fontsize=8, proportion=True)
    plt.title("Arbre pédagogique de profondeur 3 - illustration distincte du modèle final")
    sauver("10_arbre_pedagogique.png")
