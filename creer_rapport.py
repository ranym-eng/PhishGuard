"""Construit le rapport PDF depuis les résultats réellement calculés."""

import json
from pathlib import Path
from xml.sax.saxutils import escape

import joblib
import matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                               Image, PageBreak, KeepTogether)

from features import FEATURES, DESCRIPTIONS

BASE = Path(__file__).resolve().parent
BLEU = colors.HexColor("#132c41")
VERT = colors.HexColor("#11766c")
GRIS = colors.HexColor("#586d7f")


def creer_rapport():
    meta = json.loads((BASE / "resultats/metriques.json").read_text(encoding="utf-8"))
    bilan = json.loads((BASE / "resultats/bilan_donnees.json").read_text(encoding="utf-8"))
    figures = BASE / "resultats/figures"
    sortie = BASE / "output/pdf/rapport_phishguard.pdf"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    polices = Path(matplotlib.get_data_path()) / "fonts/ttf"
    pdfmetrics.registerFont(TTFont("DejaVu", str(polices / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(polices / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TextePG", fontName="DejaVu", fontSize=9.5, leading=15,
                              textColor=BLEU, spaceAfter=10))
    styles.add(ParagraphStyle(name="PetitPG", parent=styles["TextePG"], fontSize=8, leading=12, textColor=GRIS))
    styles.add(ParagraphStyle(name="TitrePG", fontName="DejaVu-Bold", fontSize=22, leading=28,
                              textColor=BLEU, spaceAfter=18))
    styles.add(ParagraphStyle(name="InterPG", fontName="DejaVu-Bold", fontSize=12, leading=17,
                              textColor=VERT, spaceBefore=10, spaceAfter=9))
    styles.add(ParagraphStyle(name="CellulePG", fontName="DejaVu", fontSize=8, leading=11, textColor=BLEU))
    contenu = []
    def propre(s):
        return str(s).replace("’", "'").replace("–", "-").replace("—", "-").replace("\u202f", " ")
    def p(s, style="TextePG"):
        return Paragraph(propre(s), styles[style])
    def texte(s, style="TextePG"):
        contenu.append(p(s, style))
    def titre(s):
        contenu.append(p(s, "TitrePG"))
    def inter(s):
        contenu.append(p(s, "InterPG"))
    def page(s):
        if contenu:
            contenu.append(PageBreak())
        titre(s)
    def tableau(lignes, largeurs=None):
        cellules = [[p(escape(propre(v)).replace("\n", "<br/>"), "CellulePG") for v in ligne] for ligne in lignes]
        t = Table(cellules, colWidths=largeurs, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4f0ed")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, VERT),
            ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#dce5eb")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        contenu.extend([t, Spacer(1, 12)])
    def image(nom, largeur=460):
        chemin = figures / nom
        w, h = ImageReader(str(chemin)).getSize()
        contenu.append(Image(str(chemin), width=largeur, height=largeur * h / w, hAlign="CENTER"))
        contenu.append(Spacer(1, 8))
    def pct(x):
        return f"{x * 100:.2f} %".replace(".", ",")
    def entier(x):
        return f"{int(x):,}".replace(",", " ")

    contenu.append(Spacer(1, 44))
    texte("INSTITUT SUPERIEUR D'INFORMATIQUE DU KEF", "PetitPG")
    contenu.append(Spacer(1, 40))
    contenu.append(Paragraph("PhishGuard", ParagraphStyle(name="CouverturePG", fontName="DejaVu-Bold",
                            fontSize=43, leading=52, textColor=BLEU)))
    contenu.append(Spacer(1, 12))
    contenu.append(p("Détection de liens de phishing<br/>par Machine Learning", "TitrePG"))
    texte("Construction, évaluation et déploiement d'un modèle avec API et application web.")
    contenu.append(Spacer(1, 25))
    tableau([["Réalisation", "Encadrement"], ["Tasnym Mejri\nLicence 3 - Génie logiciel",
             "Matière : Machine Learning\nEnseignante : Raouia BOUABDALLAH"]], [233, 233])
    texte("Date du rendu préparé : 6 décembre 2026.", "PetitPG")
    contenu.append(Spacer(1, 22))
    tableau([["Modèle retenu", "Exactitude test", "F1 phishing test"],
             [meta["modele"], pct(meta["test"]["exactitude"]), f"{meta['test']['f1']:.4f}"]], [200, 133, 133])
    texte("Ces résultats portent sur un test de " + entier(meta["partage"]["test"]["lignes"]) +
          " URL séparées par domaine. Ils ne constituent pas une garantie de protection sur Internet. "
          "Le rapport décrit les erreurs et les biais du dataset.", "PetitPG")

    page("1. Objectif et données")
    texte("Le phishing utilise des liens trompeurs pour conduire un utilisateur vers un contenu malveillant. "
          "PhishGuard est un prototype pédagogique de classification binaire : il transforme le texte d'une URL "
          "en huit caractéristiques numériques, prédit une classe et expose le résultat via Flask. "
          "L'application ne visite pas le site et ne vérifie pas sa réputation actuelle.")
    inter("Source et traçabilité")
    texte("Le jeu PhiUSIIL Phishing URL (Website), publié par Arvind Prasad et Shalini Chandra en 2024 sur UCI, "
          "est distribué sous licence CC BY 4.0. Les étiquettes sont fournies par les auteurs ; elles ne sont pas "
          "fabriquées à partir d'une règle sur HTTPS ou la longueur. L'empreinte SHA-256 du CSV est conservée "
          "dans resultats/bilan_donnees.json. Le corpus original fournit 54 caractéristiques, dont certaines "
          "proviennent du contenu HTML. Le projet conserve les colonnes URL et label puis recalcule ses propres variables.")
    tableau([["Etape", "Nombre / constat"], ["URL originales", entier(bilan["lignes_initiales"])],
             ["Valeurs manquantes (URL / label)", "0 / 0"],
             ["URL à étiquettes contradictoires", bilan["url_etiquettes_contradictoires"]],
             ["Doublons retirés", bilan["doublons_retires"]],
             ["Adresses invalides retirées", bilan["url_invalides_retirees"]],
             ["URL conservées", entier(bilan["lignes_nettoyees"])],
             ["Domaines principaux distincts", entier(bilan["domaines_distincts"])],
             ["Légitimes / phishing après nettoyage", f"{entier(bilan['classes']['legitime'])} / {entier(bilan['classes']['phishing'])}"]], [280, 186])
    inter("Convention des classes")
    texte("Le CSV original utilise label = 1 pour une URL légitime et label = 0 pour le phishing. "
          "Le projet crée phishing = 1 - label. Toutes les métriques de précision, rappel et F1 utilisent "
          "donc le phishing comme classe positive (1). La classe 0 désigne une URL légitime.")
    texte("Les variables originales sont URL (texte) et label (entier). Après préparation, les huit variables "
          "sont numériques entières. Le domaine principal sert uniquement au découpage et n'est pas une entrée du modèle.")

    page("2. Variables et exploration")
    texte("Les huit variables sont recalculées depuis l'URL par features.py, partagé avec l'API. "
          "Les variables originales basées sur le HTML ou une information externe ne sont pas utilisées. "
          "Cette cohérence permet de traiter une nouvelle URL avec les mêmes calculs que pendant l'entraînement.")
    tableau([["Variable", "Définition"]] + [[c, DESCRIPTIONS[c]] for c in FEATURES], [155, 311])
    inter("Justification du choix")
    texte("Les longueurs décrivent la structure de l'adresse ; les points, tirets et chiffres quantifient "
          "certains motifs. L'arobase peut indiquer des informations d'identification intégrées à l'adresse. "
          "Le protocole et le chemin complètent cette description. Ce sont des indices statistiques : "
          "aucune de ces propriétés, isolément, ne prouve une attaque.")
    texte("Les variables ont été définies avant l'évaluation du test. Elles sont simples à expliquer et "
          "disponibles sans collecte supplémentaire. Les arbres peuvent ignorer des variables peu utiles. "
          "Les corrélations et importances permettent de discuter leur contribution sans interprétation causale.")
    texte("Le code valide les schémas HTTP(S), les noms d'hôtes et les ports. Il accepte les domaines "
          "internationaux et les adresses IP syntaxiquement valides, et refuse les espaces internes. "
          "Les URL restent du texte et ne deviennent pas des liens cliquables dans l'interface.")

    page("3. Distribution et relations")
    image("01_classes.png", 420)
    texte("La proportion de phishing est de " + pct(bilan["classes"]["phishing"] / bilan["lignes_nettoyees"]) +
          ". Les classes ne sont pas égales, mais les deux sont largement représentées. "
          "L'exactitude seule serait insuffisante : la précision et le rappel du phishing sont aussi mesurés.")
    image("02_longueurs.png", 460)
    texte("Les distributions de longueur diffèrent entre les deux classes dans ce corpus. Les boîtes "
          "montrent leur dispersion sur un échantillon d'apprentissage ; les valeurs extrêmes sont masquées "
          "pour la lisibilité. Une règle du type 'URL longue = phishing' ne suffit pas à généraliser.", "PetitPG")

    page("4. Corrélations et protocole")
    image("03_correlations.png", 440)
    texte("La longueur de l'URL et celle du chemin sont liées par construction. La variable HTTPS est "
          "fortement associée à la classe dans le corpus. Les corrélations sont calculées sur l'apprentissage, "
          "sans ajuster les variables à partir des performances du test. Une corrélation de Pearson "
          "ne résume pas toutes les relations non linéaires apprises par les arbres.")
    inter("Découpage par domaine principal")
    texte("GroupShuffleSplit réserve 20 % des domaines au test (graine 42). Dans les domaines restants, "
          "25 % sont réservés à la validation (graine 43). La liste de suffixes tldextract inclut les suffixes "
          "privés et fonctionne hors ligne. Un contrôle automatique vérifie l'absence de domaine commun "
          "entre les trois ensembles. Les proportions de lignes diffèrent des proportions de domaines.")
    tableau([["Ensemble", "URL", "Domaines", "Phishing"]] + [
        [nom.capitalize(), entier(v["lignes"]), entier(v["domaines"]), entier(v["phishing"])]
        for nom, v in meta["partage"].items()], [160, 100, 106, 100])

    page("5. Modélisation et sélection")
    texte("Quatre candidats sont comparés : une référence constante qui prédit la classe majoritaire, "
          "deux arbres de décision de profondeurs différentes et une Random Forest. Les arbres ne nécessitent "
          "pas de standardisation des huit variables numériques. Les paramètres sont fixés avant le test.")
    tableau([["Candidat", "Précision", "Rappel", "F1 validation"]] + [
        [r["modele"], pct(r["precision"]), pct(r["rappel"]), f"{r['f1']:.4f}"]
        for r in meta["comparaison_validation"]], [190, 92, 92, 92])
    image("04_comparaison.png", 420)
    texte("Le modèle retenu est " + meta["modele"] +
          ", choisi par son F1 de validation. Les écarts entre les trois modèles appris sont faibles ; "
          "ils ne démontrent pas une supériorité universelle de la forêt. La référence majoritaire a un F1 "
          "nul pour le phishing, car elle ne prédit aucune alerte.")
    inter("Paramètres et modèle sauvegardé")
    params = meta["parametres"]
    detail = (f"La forêt utilise {params['n_estimators']} arbres, " if "n_estimators" in params
              else "L'arbre utilise ")
    texte(detail + f"une profondeur maximale de {params['max_depth']} et au moins "
          f"{params['min_samples_leaf']} exemples par feuille, avec random_state = 42. "
          "Le seuil reste 0,5 : un score supérieur ou égal donne la classe phishing, y compris en cas d'égalité. "
          "Les limites de profondeur et de taille des feuilles contrôlent la complexité. "
          "Après sélection, un clone est entraîné sur apprentissage + validation. "
          "Ce modèle est sauvegardé avec Joblib et évalué une fois sur le test réservé.")

    page("6. Evaluation finale")
    tableau([["Métrique - phishing positif", "Test indépendant"],
        ["Exactitude", pct(meta["test"]["exactitude"])], ["Précision", pct(meta["test"]["precision"])],
        ["Rappel", pct(meta["test"]["rappel"])], ["F1-score", f"{meta['test']['f1']:.6f}"],
        ["ROC AUC / Average Precision", f"{meta['test']['roc_auc']:.6f} / {meta['test']['pr_auc']:.6f}"]], [290, 176])
    image("05_confusion.png", 310)
    vn, fp = meta["matrice_confusion"][0]
    fn, vp = meta["matrice_confusion"][1]
    texte(f"Sur {entier(vn + fp + fn + vp)} URL : {entier(vn)} légitimes correctement reconnues, "
          f"{entier(fp)} fausses alertes, {entier(fn)} phishing manqués et {entier(vp)} phishing détectés. "
          "La précision indique la fiabilité des alertes sur ce test ; le rappel mesure les phishing retrouvés. "
          "Le F1 équilibre ces deux aspects. Les erreurs restent présentes malgré un score global élevé.")
    texte("ROC AUC mesure le classement des scores à plusieurs seuils. Average Precision résume "
          "la courbe précision-rappel. Ces métriques ne modifient pas le seuil utilisé dans l'API.", "PetitPG")

    page("7. Résidus et fiabilité des scores")
    image("07_residus.png", 460)
    texte("Pour respecter la consigne du graphique résiduel dans une classification binaire, le résidu "
          "est défini par e = y - score. Les deux bandes sont attendues car y vaut 0 ou 1. "
          "Un résidu proche de +1 traduit un phishing fortement sous-estimé ; proche de -1, une fausse alerte "
          "avec score élevé. On n'applique pas les hypothèses de normalité et d'homoscédasticité d'une régression linéaire.")
    image("09_calibration.png", 285)
    texte("La courbe compare les scores moyens aux fréquences réelles de phishing dans dix intervalles. "
          f"Le score de Brier sur le test vaut {meta['test']['brier']:.6f}. "
          "Les classes et les scores sont des estimations ; aucune calibration externe n'a été réalisée. "
          "L'interface parle donc de score du modèle et de lien probablement légitime.", "PetitPG")

    page("8. Interprétation et limites")
    image("08_importances.png", 420)
    texte("Les importances sont les réductions d'impureté des arbres. Elles décrivent l'usage des variables "
          "dans le modèle, sans prouver une causalité et avec un biais possible envers les variables numériques "
          "ayant de nombreuses valeurs. L'URL et le domaine textuel ne sont pas des entrées de la forêt.")
    inter("Biais de collecte et expérience sans HTTPS")
    texte("Dans le corpus nettoyé, 100 % des URL légitimes et " +
          pct(meta["proportions_https"]["1"]) + " des URL de phishing utilisent HTTPS. "
          "Le protocole est donc très informatif dans ce dataset. En situation réelle, une URL de phishing "
          "peut aussi utiliser HTTPS et une URL HTTP n'est pas nécessairement malveillante.")
    texte("Une expérience prédéfinie retire la variable HTTPS, réentraîne le même type de modèle sur "
          "l'apprentissage et l'évalue sur validation : F1 = " +
          f"{meta['ablation_sans_https_validation']['f1']:.4f}" + ". "
          "Cette mesure porte sur validation, pas sur le test ; les deux scores ne doivent pas être "
          "comparés comme s'ils provenaient du même ensemble. Elle montre que les autres variables "
          "portent aussi un signal, sans supprimer les autres biais du corpus.")
    texte("La séparation par domaine réduit les recouvrements de sites, mais il n'y a pas de test temporel "
          "ni de corpus externe récent. Des campagnes nouvelles, des redirections et le contenu des pages "
          "restent hors du périmètre. Aucune performance n'est revendiquée au-delà de ce protocole.")

    page("9. API et vérifications")
    texte("Flask sert l'interface et les routes REST. Le modèle est chargé une fois depuis "
          "model/phishguard.joblib. L'API appelle la même fonction extraire_variables que l'entraînement. "
          "Waitress sert l'application sur 127.0.0.1:5000, avec quatre threads et sans mode debug.")
    tableau([["Route", "Fonction"], ["POST /api/predict", "Analyse d'une URL dans un objet JSON"],
             ["GET /api/health", "Etat de disponibilité du modèle"], ["GET /api/metrics", "Métriques, paramètres et partitions"],
             ["GET /api/features", "Définition des huit variables"], ["GET /api/examples", "Exemples de démonstration du test"]], [180, 286])
    inter("Contrat et cas d'erreur")
    texte('Entrée : <font name="DejaVu-Bold">{&quot;url&quot;:&quot;https://example.com/&quot;}</font>. '
          "La réponse contient la classe, le score, le seuil, le domaine, les variables et un message de limite. "
          "Le JSON de réponse réellement obtenu est conservé dans verification/reponse_api.json.")
    texte("Un objet JSON incorrect ou une URL invalide donne HTTP 400 ; une requête trop volumineuse donne "
          "413 ; un modèle absent donne 503 ; les routes et méthodes incorrectes donnent 404 et 405. "
          "La limite est de 4 096 caractères pour une URL et de 32 768 octets pour une requête.")
    inter("Tests")
    texte("Dix tests automatisés regroupent les cas de validation, JSON, méthodes HTTP, taille, ressources "
          "et modèle absent. Ils recalculent les métriques depuis les prédictions du test, vérifient "
          "l'absence de domaines communs et comparent douze réponses API aux scores sauvegardés. "
          "Un test interdit toute création de connexion réseau pendant la prédiction.")
    texte("La documentation API.txt donne les appels curl et la procédure Postman. Les vérifications "
          "complémentaires et leurs limites sont consignées dans verification/bilan_verification.json.")

    page("10. Application web et utilisation")
    texte("L'interface propose trois espaces : analyser un lien, consulter les résultats du modèle, "
          "et comprendre les huit variables. Le formulaire donne un état de chargement et des erreurs "
          "compréhensibles. Les exemples sont des boutons de copie, jamais des liens vers des sites de phishing.")
    capture = BASE / "verification/interface_bureau.png"
    if capture.exists():
        w, h = ImageReader(str(capture)).getSize()
        contenu.append(Image(str(capture), width=466, height=min(350, 466 * h / w), hAlign="CENTER"))
        contenu.append(Spacer(1, 12))
    inter("Démonstration")
    texte("1. Lancer python app.py et ouvrir http://127.0.0.1:5000.<br/>"
          "2. Copier un exemple ou saisir une URL complète, puis choisir Analyser le lien.<br/>"
          "3. Lire l'estimation, le score et les huit valeurs calculées.<br/>"
          "4. Exporter le résultat en JSON ; revoir ou effacer l'historique de session.<br/>"
          "5. Consulter l'onglet des résultats puis essayer une saisie invalide.")
    texte("L'historique est uniquement en mémoire JavaScript et disparaît au rechargement. Les textes "
          "saisis sont affichés avec textContent, sans interprétation HTML. La page utilise des ressources "
          "locales et comporte des règles CSS pour petits écrans. Les tests disponibles sont inclus dans verification/.")
    if not capture.exists():
        texte("Limite de vérification : l'outil de navigateur de l'environnement a expiré. "
              "Le rendu visuel et les interactions dans un navigateur n'ont donc pas été validés. "
              "L'API a été vérifiée par tests Flask et par requêtes HTTP réelles ; la syntaxe JavaScript "
              "et les références aux éléments de la page ont été contrôlées séparément.", "PetitPG")

    page("11. Conclusion et reproduction")
    texte("PhishGuard couvre les étapes du mini-projet : analyse d'un dataset étiqueté, choix de variables, "
          "construction et comparaison de modèles, évaluation indépendante, sauvegarde, API documentée "
          "et interface interactive. Les scripts et le notebook permettent de comprendre le chemin "
          "entre une URL et une prédiction. Les chiffres sont issus des résultats calculés et des contrôles automatiques.")
    inter("Perspectives")
    texte("Priorité : tester sur un corpus indépendant récent et étudier les biais de collecte, "
          "avec une séparation temporelle lorsque les dates sont disponibles. Une calibration sur des données "
          "dédiées et l'ajout de caractéristiques lexicales pourraient être étudiés. Un déploiement cloud "
          "avec HTTPS et une chaîne CI/CD constituent des extensions ; le présent rendu livre l'application locale.")
    inter("Commandes principales")
    tableau([["Action", "Commande (environnement activé)"],
             ["Installer", "python -m pip install -r requirements.txt"], ["Lancer l'application", "python app.py"],
             ["Reproduire l'entraînement", "python entrainer.py"], ["Exécuter le notebook", "python creer_notebook.py"],
             ["Reconstruire le PDF", "python creer_rapport.py"], ["Vérifier", "python -m unittest -v"]], [180, 286])
    texte("Versions utilisées : " + "; ".join(f"{k} {v}" for k, v in meta["versions"].items()) + ".", "PetitPG")
    inter("Références")
    texte("Prasad, A. et Chandra, S. (2024). PhiUSIIL Phishing URL (Website). UCI. "
          '<link href="https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset" color="#11766c">Page officielle du dataset</link>. '
          'DOI : <link href="https://doi.org/10.1016/j.cose.2023.103545" color="#11766c">10.1016/j.cose.2023.103545</link>. '
          'Licence <link href="https://creativecommons.org/licenses/by/4.0/" color="#11766c">CC BY 4.0</link>. '
          "Transformations : nettoyage, inversion du label et extraction de huit variables.", "PetitPG")
    texte('Documentation officielle : <link href="https://scikit-learn.org/stable/" color="#11766c">scikit-learn</link> ; '
          '<link href="https://flask.palletsprojects.com/en/stable/" color="#11766c">Flask</link> ; '
          '<link href="https://docs.python.org/3/library/urllib.parse.html" color="#11766c">urllib.parse</link>.', "PetitPG")

    def decoration(canvas, document):
        canvas.setStrokeColor(colors.HexColor("#dce6ec"))
        canvas.line(48, 805, 547, 805)
        canvas.setFont("DejaVu", 8)
        canvas.setFillColor(GRIS)
        canvas.drawString(48, 816, "PHISHGUARD / MACHINE LEARNING")
        canvas.drawString(48, 28, "Tasnym Mejri - ISI Kef - Décembre 2026")
        canvas.drawRightString(547, 28, str(document.page))
    doc = SimpleDocTemplate(str(sortie), pagesize=(595.28, 841.89), leftMargin=64, rightMargin=64,
                            topMargin=58, bottomMargin=51, title="PhishGuard - Mini-projet Machine Learning",
                            author="Tasnym Mejri", subject="Construction, évaluation et déploiement d'un modèle")
    doc.build(contenu, onFirstPage=decoration, onLaterPages=decoration)
    print("Rapport créé :", sortie, flush=True)


if __name__ == "__main__":
    creer_rapport()
