"""Vérifications utiles : entrées, API réelle, métriques et séparation des domaines."""

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

from app import BASE, creer_application
from features import FEATURES, extraire_variables, valider_url


class TestPhishGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = creer_application().test_client()
        cls.paquet = joblib.load(BASE / "model" / "phishguard.joblib")

    def test_extraction_connue(self):
        self.assertEqual(extraire_variables("https://example.com/a-12?q=3"), {
            "longueur_url": 28, "longueur_domaine": 11, "nb_points": 1,
            "nb_tirets": 1, "nb_chiffres": 3, "presence_arobase": 0,
            "https": 1, "longueur_chemin": 5,
        })

    def test_adresses_valides(self):
        for url in [" https://example.com/ ", "HTTP://EXAMPLE.COM/a", "https://127.0.0.1/",
                    "https://[2001:db8::1]/", "https://école.fr/accueil", "https://example.com:8080/"]:
            with self.subTest(url=url):
                self.assertIsInstance(valider_url(url), str)

    def test_adresses_invalides(self):
        for url in [None, 42, [], {}, "", "example.com", "javascript:alert(1)",
                    "ftp://example.com", "https://", "https://a b.com", "https://example.com:99999",
                    "https://[broken", "https://-bad.com", "https://example.com/\nabc",
                    "https://a", "https://example.com/" + "a" * 4096]:
            with self.subTest(url=str(url)[:50]):
                self.assertEqual(self.client.post("/api/predict", json={"url": url}).status_code, 400)

    def test_json_invalide_et_mauvaise_methode(self):
        for donnees in [[], "texte", None, {}, {"autre": "x"}]:
            self.assertEqual(self.client.post("/api/predict", json=donnees).status_code, 400)
        self.assertEqual(self.client.post("/api/predict", data="{", content_type="application/json").status_code, 400)
        self.assertEqual(self.client.get("/api/predict").status_code, 405)
        self.assertEqual(self.client.post("/api/predict", data="a" * 40000).status_code, 413)

    def test_api_identique_au_modele_sauvegarde(self):
        test = pd.read_csv(BASE / "resultats" / "predictions_test.csv").sample(12, random_state=19)
        for _, ligne in test.iterrows():
            with self.subTest(url=ligne.URL[:60]):
                reponse = self.client.post("/api/predict", json={"url": ligne.URL})
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(reponse.json["variables"], extraire_variables(ligne.URL))
                self.assertAlmostEqual(reponse.json["score_phishing"], ligne.score_phishing, places=12)
                self.assertEqual(reponse.json["classe"], ligne.prediction)

    def test_aucune_connexion_au_site(self):
        with patch("socket.create_connection", side_effect=AssertionError("Connexion réseau interdite")):
            self.assertEqual(self.client.post("/api/predict", json={"url": "https://127.0.0.1/"}).status_code, 200)

    def test_pages_et_ressources(self):
        for route in ["/", "/static/style.css", "/static/script.js", "/static/shield.svg",
                      "/api/health", "/api/metrics", "/api/features", "/api/examples",
                      "/figures/05_confusion.png"]:
            with self.subTest(route=route):
                reponse = self.client.get(route)
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(reponse.headers["X-Content-Type-Options"], "nosniff")
                reponse.close()
        self.assertEqual(self.client.get("/figures/inconnu.png").status_code, 404)
        class LireIdentifiants(HTMLParser):
            def __init__(self):
                super().__init__()
                self.identifiants = []
            def handle_starttag(self, tag, attrs):
                self.identifiants.extend(v for k, v in attrs if k == "id")
        page = LireIdentifiants()
        page.feed(self.client.get("/").get_data(as_text=True))
        self.assertEqual(len(page.identifiants), len(set(page.identifiants)))
        script = (BASE / "static/script.js").read_text(encoding="utf-8")
        references = set(re.findall(r'\$\("#([^" ]+)"\)', script))
        self.assertTrue(references.issubset(set(page.identifiants)))
        for panneau in ["analyse", "resultats", "comprendre"]:
            self.assertIn("panel-" + panneau, page.identifiants)

    def test_modele_absent(self):
        client = creer_application(BASE / "model" / "absent.joblib").test_client()
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/api/health").status_code, 503)
        self.assertEqual(client.post("/api/predict", json={"url": "https://example.com"}).status_code, 503)

    def test_domaines_et_doublons_separes(self):
        df = pd.read_csv(BASE / "data" / "repartition.csv")
        self.assertFalse(df.URL.duplicated().any())
        self.assertEqual(int(df.groupby("domaine_groupe").ensemble.nunique().max()), 1)
        for _, partie in df.groupby("ensemble"):
            self.assertEqual(set(partie.phishing.unique()), {0, 1})

    def test_metriques_recalculees(self):
        df = pd.read_csv(BASE / "resultats" / "predictions_test.csv")
        mesures = self.paquet["metadata"]["test"]
        for cle, fonction in [("exactitude", accuracy_score), ("precision", precision_score),
                              ("rappel", recall_score), ("f1", f1_score)]:
            self.assertAlmostEqual(mesures[cle], fonction(df.phishing, df.prediction), places=12)
        self.assertTrue(np.allclose(df.residu, df.phishing - df.score_phishing))
        self.assertTrue(df.score_phishing.between(0, 1).all())


if __name__ == "__main__":
    unittest.main(verbosity=2)
