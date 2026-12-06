"""Tests HTTP réels avec Requests et, s'il est installé, curl."""

import json
import threading
import shutil
import subprocess
from pathlib import Path

import requests
from waitress import create_server
from app import app

BASE = Path(__file__).resolve().parent


def verifier():
    dossier = BASE / "verification"
    dossier.mkdir(exist_ok=True)
    serveur = create_server(app, host="127.0.0.1", port=5073, threads=4)
    threading.Thread(target=serveur.run, daemon=True).start()
    base = "http://127.0.0.1:5073"
    requete = {"url": "https://example.com/"}
    tests = []
    for route in ["/", "/api/health", "/api/metrics", "/static/script.js"]:
        r = requests.get(base + route, timeout=5)
        assert r.status_code == 200
        tests.append({"route": route, "statut": r.status_code})
    reponse = requests.post(base + "/api/predict", json=requete, timeout=5)
    assert reponse.status_code == 200
    erreur = requests.post(base + "/api/predict", json={"url": ""}, timeout=5)
    assert erreur.status_code == 400
    (dossier / "requete_api.json").write_text(json.dumps(requete), encoding="utf-8")
    (dossier / "reponse_api.json").write_text(json.dumps(reponse.json(), ensure_ascii=False, indent=2), encoding="utf-8")
    bilan = {"tests_get": tests, "prediction": 200, "url_vide": 400}
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl:
        appel = subprocess.run([curl, "--silent", "--show-error", "--fail", "--max-time", "10",
                   "-H", "Content-Type: application/json", "--data-binary",
                   "@" + str(dossier / "requete_api.json"), base + "/api/predict"],
                   capture_output=True, text=True, encoding="utf-8", timeout=15, check=True)
        assert json.loads(appel.stdout)["score_phishing"] == reponse.json()["score_phishing"]
        bilan["curl"] = "Réponse identique à Requests, code de sortie 0"
    else:
        bilan["curl"] = "Non installé ; tests HTTP réalisés avec Requests"
    (dossier / "http.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf-8")
    serveur.close()
    print("Tests HTTP réels réussis.", flush=True)


if __name__ == "__main__":
    verifier()
