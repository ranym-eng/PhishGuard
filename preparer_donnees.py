"""Télécharge le CSV officiel, nettoie les URL et calcule les huit variables."""

import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

import pandas as pd
import requests
import tldextract

from features import FEATURES, extraire_variables, valider_url

BASE = Path(__file__).resolve().parent
SOURCE = "https://archive.ics.uci.edu/static/public/967/phiusiil+phishing+url+dataset.zip"
CSV_BRUT = BASE / "data" / "PhiUSIIL_Phishing_URL_Dataset.csv"


def telecharger():
    """Une seule adresse de téléchargement fixe ; jamais les URL du dataset."""
    CSV_BRUT.parent.mkdir(exist_ok=True)
    if not CSV_BRUT.exists():
        print("Téléchargement du dataset officiel UCI...", flush=True)
        reponse = requests.get(SOURCE, timeout=120)
        reponse.raise_for_status()
        with ZipFile(io.BytesIO(reponse.content)) as archive:
            noms = [n for n in archive.namelist() if n.lower().endswith(".csv")]
            if len(noms) != 1:
                raise ValueError("L'archive UCI doit contenir un seul CSV.")
            CSV_BRUT.write_bytes(archive.read(noms[0]))
    return pd.read_csv(CSV_BRUT, usecols=["URL", "label"])


def preparer():
    brut = telecharger()
    bilan = {
        "source": SOURCE, "source_page": "https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset",
        "licence": "CC BY 4.0", "auteurs": "Arvind Prasad et Shalini Chandra (2024)",
        "sha256_csv_brut": hashlib.sha256(CSV_BRUT.read_bytes()).hexdigest(),
        "lignes_initiales": len(brut), "types_originaux": brut.dtypes.astype(str).to_dict(),
        "valeurs_manquantes": brut.isna().sum().astype(int).to_dict(),
    }
    df = brut.dropna().copy()
    df["URL"] = df["URL"].str.strip()
    if not set(df["label"].unique()).issubset({0, 1}):
        raise ValueError("Étiquettes inattendues dans le CSV UCI.")
    conflits = df.groupby("URL")["label"].nunique()
    mauvaises = conflits[conflits > 1].index
    bilan["url_etiquettes_contradictoires"] = len(mauvaises)
    df = df[~df["URL"].isin(mauvaises)].copy()
    bilan["doublons_retires"] = int(df.duplicated("URL").sum())
    df = df.drop_duplicates("URL")

    def est_valide(url):
        try:
            valider_url(url)
            return True
        except ValueError:
            return False

    valides = df["URL"].map(est_valide)
    bilan["url_invalides_retirees"] = int((~valides).sum())
    df = df[valides].reset_index(drop=True)
    df["phishing"] = 1 - df.pop("label").astype(int)
    print(f"Extraction des variables pour {len(df):,} URL...", flush=True)
    variables = pd.DataFrame(df["URL"].map(extraire_variables).tolist(), columns=FEATURES)
    df = pd.concat([df, variables], axis=1)
    # La liste des suffixes est livrée avec la bibliothèque : aucun accès réseau.
    extracteur = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None,
                                      include_psl_private_domains=True)

    def domaine_principal(url):
        hote = urlsplit(url).hostname.lower().rstrip(".")
        morceaux = extracteur(hote)
        return morceaux.top_domain_under_public_suffix or hote

    df["domaine_groupe"] = df["URL"].map(domaine_principal)
    bilan.update({"lignes_nettoyees": len(df), "domaines_distincts": int(df["domaine_groupe"].nunique()),
                  "classes": {"legitime": int((df.phishing == 0).sum()),
                              "phishing": int((df.phishing == 1).sum())},
                  "types_prepares": df.dtypes.astype(str).to_dict()})
    df.to_csv(BASE / "data" / "urls_preparees.csv", index=False)
    (BASE / "resultats").mkdir(exist_ok=True)
    (BASE / "resultats" / "bilan_donnees.json").write_text(
        json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(bilan, ensure_ascii=False, indent=2), flush=True)
    return df, bilan


if __name__ == "__main__":
    preparer()
