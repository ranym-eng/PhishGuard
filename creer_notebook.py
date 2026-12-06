"""Génère ET exécute le notebook pédagogique avec le Python qui lance ce script."""

import json
import os
from pathlib import Path
import sys

import nbformat as nbf
from nbclient import NotebookClient
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager

BASE = Path(__file__).resolve().parent


def creer_notebook():
    nb = nbf.v4.new_notebook()
    cellules = []
    def texte(contenu):
        cellules.append(nbf.v4.new_markdown_cell(contenu))
    def code(contenu):
        cellules.append(nbf.v4.new_code_cell(contenu))

    texte("# PhishGuard - Mini-projet Machine Learning\n"
          "**Tasnym Mejri - ISI Kef - L3**  \nEnseignante : Raouia BOUABDALLAH.\n\n"
          "Objectif : classer une URL avec huit variables calculées depuis son texte, "
          "puis utiliser le modèle dans une API Flask et une interface web. "
          "Ce notebook contient des sorties réellement exécutées.\n\n"
          "Source : [PhiUSIIL, UCI](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset), "
          "Prasad et Chandra (2024), CC BY 4.0. "
          "Notre convention : **phishing = 1**, légitime = 0 (inverse de la colonne label originale).")
    code("from pathlib import Path\nimport os, json\nBASE = Path.cwd()\n"
         "os.environ['MPLCONFIGDIR'] = str(BASE / '.cache' / 'matplotlib')\n"
         "import pandas as pd\nimport numpy as np\nimport seaborn as sns\nimport matplotlib.pyplot as plt\n"
         "from IPython.display import display, Image\nfrom features import FEATURES, DESCRIPTIONS, extraire_variables\n"
         "df = pd.read_csv(BASE / 'data/urls_preparees.csv')\n"
         "bilan = json.loads((BASE / 'resultats/bilan_donnees.json').read_text(encoding='utf-8'))\n"
         "meta = json.loads((BASE / 'resultats/metriques.json').read_text(encoding='utf-8'))\n"
         "print('Dimensions :', df.shape)\ndisplay(df.head())")
    texte("## 1. Description et nettoyage\nLes identifiants et les variables issues du contenu HTML "
          "ne sont pas utilisés. Les URL manquantes, invalides et les doublons sont retirés ; "
          "les étiquettes contradictoires sont recherchées. `preparer_donnees.py` conserve les comptes et l'empreinte SHA-256 du CSV source.")
    code("display(pd.DataFrame({'type': df.dtypes.astype(str), 'manquants': df.isna().sum()}))\n"
         "display(pd.Series(bilan))\n"
         "display(pd.DataFrame({'variable': FEATURES, 'definition': [DESCRIPTIONS[c] for c in FEATURES]}))")
    code("sns.set_theme(style='whitegrid')\n"
         "sns.countplot(data=df, x='phishing', hue='phishing', palette=['#147c75', '#d15c44'], legend=False)\n"
         "plt.xticks([0, 1], ['Légitime', 'Phishing'])\nplt.title('Répartition après nettoyage')\nplt.ylabel('Nombre d’URL')\nplt.show()")
    texte("## 2. Séparation des données\nLes domaines principaux sont obtenus avec la liste de suffixes "
          "livrée par tldextract, sans requête réseau. On réserve 20 % des **domaines** pour le test, "
          "puis 25 % des domaines restants pour la validation. Les proportions exactes des **lignes** "
          "diffèrent car un domaine peut avoir plusieurs URL. Le choix du modèle dépend uniquement de la validation.")
    code("repartition = pd.read_csv(BASE / 'data/repartition.csv')\n"
         "assert df.URL.equals(repartition.URL)\n"
         "assert repartition.groupby('domaine_groupe').ensemble.nunique().max() == 1\n"
         "train = df[repartition.ensemble == 'apprentissage']\n"
         "validation = df[repartition.ensemble == 'validation']\n"
         "test = df[repartition.ensemble == 'test']\n"
         "display(pd.DataFrame(meta['partage']).T)\nprint('Aucun domaine commun entre les trois ensembles.')")
    texte("## 3. Analyse exploratoire sur l'apprentissage\nLes longueurs, chiffres et séparateurs "
          "décrivent la structure des liens. Leur intérêt est empirique : une URL longue n'est pas "
          "automatiquement malveillante. Une corrélation décrit une association et ne démontre pas une cause. "
          "Les variables ont été définies avant l'évaluation finale et sont disponibles pour une nouvelle URL.")
    code("display(Image(filename=str(BASE / 'resultats/figures/02_longueurs.png')))\n"
         "display(Image(filename=str(BASE / 'resultats/figures/03_correlations.png')))\n"
         "display(train[FEATURES + ['phishing']].corr()['phishing'].sort_values())")
    texte("## 4. Construction et comparaison\nUn arbre peu profond est facile à expliquer. "
          "Une Random Forest combine plusieurs arbres. La référence majoritaire vérifie qu'un modèle "
          "fait mieux qu'une réponse constante. Les arbres n'exigent pas de standardisation. "
          "La profondeur et le nombre minimum d'exemples par feuille limitent la complexité.")
    code("from sklearn.dummy import DummyClassifier\nfrom sklearn.tree import DecisionTreeClassifier\n"
         "from sklearn.ensemble import RandomForestClassifier\nfrom entrainer import mesurer\n"
         "candidats = {\n"
         "    'Reference majoritaire': DummyClassifier(strategy='most_frequent'),\n"
         "    'Arbre profondeur 5': DecisionTreeClassifier(max_depth=5, min_samples_leaf=10, random_state=42),\n"
         "    'Arbre profondeur 10': DecisionTreeClassifier(max_depth=10, min_samples_leaf=10, random_state=42),\n"
         "    'Random Forest': RandomForestClassifier(n_estimators=120, max_depth=16, min_samples_leaf=3, n_jobs=-1, random_state=42),\n"
         "}\ncomparaison = []\nfor nom, modele in candidats.items():\n"
         "    modele.fit(train[FEATURES], train.phishing)\n"
         "    comparaison.append({'modele': nom, **mesurer(modele, validation[FEATURES], validation.phishing)})\n"
         "display(pd.DataFrame(comparaison).sort_values('f1', ascending=False))\n"
         "print('Choix enregistré :', meta['modele'])\nprint('Paramètres finaux :', meta['parametres'])")
    texte("## 5. Test final et graphique résiduel\nAprès sélection, le modèle est réentraîné sur "
          "apprentissage + validation. Le modèle sauvegardé est celui dont les performances de test "
          "sont affichées. La classe positive des métriques est le phishing. Un faux négatif correspond "
          "à un phishing manqué ; un faux positif à une alerte sur une URL légitime.\n\n"
          "Pour répondre à la consigne du graphique résiduel en classification : **résidu = y - score**. "
          "Les deux bandes sont normales pour une cible binaire. Des valeurs proches de +1 indiquent "
          "des phishing fortement sous-estimés ; proches de -1, de fausses alertes avec un score élevé. "
          "On ne recherche pas les hypothèses d'une régression linéaire.")
    code("import joblib\npaquet = joblib.load(BASE / 'model/phishguard.joblib')\n"
         "scores = mesurer(paquet['modele'], test[FEATURES], test.phishing)\n"
         "display(pd.Series(scores, name='Test final'))\n"
         "assert all(abs(scores[k] - meta['test'][k]) < 1e-12 for k in scores)\n"
         "display(Image(filename=str(BASE / 'resultats/figures/05_confusion.png')))\n"
         "display(Image(filename=str(BASE / 'resultats/figures/07_residus.png')))\n"
         "display(Image(filename=str(BASE / 'resultats/figures/09_calibration.png')))")
    texte("## 6. Interprétation et limites\nLe score élevé mesure une performance sur ce dataset, "
          "pas une garantie sur Internet. En particulier, toutes les URL légitimes de ce corpus utilisent HTTPS. "
          "Il existe donc un biais de collecte. L'expérience ci-dessous retire HTTPS et se limite à la "
          "validation ; elle n'a pas servi à choisir un modèle en fonction du test. Le test par domaine "
          "réduit les recouvrements de sites mais ne remplace pas une validation temporelle et externe.")
    code("print('Proportions HTTPS par classe (0 légitime, 1 phishing) :', meta['proportions_https'])\n"
         "display(pd.Series(meta['ablation_sans_https_validation'], name='Validation sans HTTPS'))\n"
         "display(Image(filename=str(BASE / 'resultats/figures/08_importances.png')))")
    texte("## 7. API et interface\n`app.py` charge une fois le modèle. La route POST `/api/predict` "
          "reçoit un objet JSON contenant une URL complète. La fonction `extraire_variables` est partagée "
          "avec l'entraînement. Les URL sont traitées comme du texte. "
          "Lancer `python app.py`, puis ouvrir http://127.0.0.1:5000 pour la démonstration.")
    code("from app import creer_application\nclient = creer_application().test_client()\n"
         "reponse = client.post('/api/predict', json={'url': 'https://example.com/'})\n"
         "assert reponse.status_code == 200\ndisplay(reponse.json)\n"
         "print('Champ vide ->', client.post('/api/predict', json={'url': ''}).status_code)")
    texte("## Conclusion\nLe projet couvre préparation, exploration, comparaison, évaluation, "
          "sauvegarde et utilisation interactive du modèle. Les perspectives sont une validation sur "
          "des URL récentes indépendantes, l'étude de nouvelles variables et une calibration "
          "sur un ensemble dédié. Les métriques doivent toujours préciser leur dataset et leur protocole.")
    nb.cells = cellules
    nb.metadata = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                   "language_info": {"name": "python", "version": sys.version.split()[0]}}
    dossier_kernel = BASE / ".work" / "kernels" / "python3"
    dossier_kernel.mkdir(parents=True, exist_ok=True)
    (dossier_kernel / "kernel.json").write_text(json.dumps({
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "Python 3", "language": "python"}), encoding="utf-8")
    gestionnaire = KernelSpecManager(kernel_dirs=[str(dossier_kernel.parent)])
    km = KernelManager(kernel_name="python3", kernel_spec_manager=gestionnaire)
    os.environ["IPYTHONDIR"] = str(BASE / ".work" / "ipython")
    os.environ["JUPYTER_RUNTIME_DIR"] = str(BASE / ".work" / "runtime")
    try:
        NotebookClient(nb, km=km, timeout=180,
                       resources={"metadata": {"path": str(BASE)}}).execute()
    finally:
        if km.has_kernel:
            km.shutdown_kernel(now=True)
            km.cleanup_resources()
    sortie = BASE / "phishguard_analyse.ipynb"
    nbf.write(nb, sortie)
    print("Notebook exécuté et enregistré :", sortie, flush=True)


if __name__ == "__main__":
    creer_notebook()
