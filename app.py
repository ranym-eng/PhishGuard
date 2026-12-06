"""API et pages Flask. Lancer avec : python app.py, puis http://127.0.0.1:5000."""

import json
from pathlib import Path
from urllib.parse import urlsplit

import joblib
import pandas as pd
from flask import Flask, abort, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import HTTPException

from features import DESCRIPTIONS, FEATURES, extraire_variables, valider_url

BASE = Path(__file__).resolve().parent


def creer_application(chemin_modele=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 32768
    chemin = Path(chemin_modele) if chemin_modele else BASE / "model" / "phishguard.joblib"
    paquet = joblib.load(chemin) if chemin.exists() else None
    if paquet and paquet["variables"] != FEATURES:
        raise ValueError("Le modèle ne correspond pas aux variables de features.py.")

    @app.before_request
    def limiter_taille():
        if request.content_length and request.content_length > app.config["MAX_CONTENT_LENGTH"]:
            abort(413)

    @app.after_request
    def entetes(reponse):
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["Referrer-Policy"] = "no-referrer"
        reponse.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
        if request.path.startswith("/api/"):
            reponse.headers["Cache-Control"] = "no-store"
        return reponse

    @app.get("/")
    def accueil():
        return render_template("index.html")

    @app.get("/api/health")
    def sante():
        return jsonify({"status": "ok" if paquet else "modele_absent", "modele_charge": bool(paquet)}), 200 if paquet else 503

    @app.get("/api/metrics")
    def metriques():
        if not paquet:
            return jsonify({"erreur": "Modèle absent. Lance python entrainer.py."}), 503
        return jsonify(paquet["metadata"])

    @app.get("/api/examples")
    def exemples():
        fichier = BASE / "resultats" / "exemples.json"
        return jsonify(json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else [])

    @app.get("/api/features")
    def variables():
        return jsonify(DESCRIPTIONS)

    @app.post("/api/predict")
    def predire():
        if not paquet:
            return jsonify({"erreur": "Modèle absent. Lance python entrainer.py."}), 503
        donnees = request.get_json(silent=True)
        if not isinstance(donnees, dict):
            return jsonify({"erreur": "Envoie un objet JSON avec le champ url."}), 400
        try:
            url = valider_url(donnees.get("url"))
            valeurs = extraire_variables(url)
        except ValueError as erreur:
            return jsonify({"erreur": str(erreur)}), 400
        X = pd.DataFrame([valeurs], columns=FEATURES)
        modele = paquet["modele"]
        score = float(modele.predict_proba(X)[0, list(modele.classes_).index(1)])
        classe = int(score >= paquet["metadata"]["seuil"])
        return jsonify({
            "url": url, "domaine": urlsplit(url).hostname,
            "prediction": "suspecte" if classe else "probablement_legitime", "classe": classe,
            "score_phishing": score, "seuil": paquet["metadata"]["seuil"],
            "variables": valeurs, "modele": paquet["metadata"]["modele"],
            "message": "Estimation à partir du texte du lien ; aucune garantie sur la sécurité du site.",
        })

    @app.get("/figures/<nom>")
    def figure(nom):
        autorises = {p.name for p in (BASE / "resultats" / "figures").glob("*.png")}
        if nom not in autorises:
            return jsonify({"erreur": "Figure introuvable."}), 404
        return send_from_directory(BASE / "resultats" / "figures", nom)

    @app.errorhandler(HTTPException)
    def erreur_http(erreur):
        messages = {413: "Requête trop volumineuse.", 404: "Ressource introuvable.",
                    405: "Méthode HTTP non autorisée."}
        return jsonify({"erreur": messages.get(erreur.code, erreur.description)}), erreur.code

    return app


app = creer_application()

if __name__ == "__main__":
    from waitress import serve
    print("PhishGuard est prêt : http://127.0.0.1:5000", flush=True)
    serve(app, host="127.0.0.1", port=5000, threads=4)
